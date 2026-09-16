# -*- coding: utf-8 -*-
"""后台工作线程：图片加载与导出，避免阻塞 UI 线程"""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QThread, Signal

from .image_loader import ImageLoader
from .metadata import MetadataReader
from .watermark import WatermarkConfig, WatermarkApplier


PREVIEW_MAX = 800  # 预览长边像素上限


def make_preview_base(image: Image.Image, max_side: int = PREVIEW_MAX) -> Image.Image:
    w, h = image.size
    long_side = max(w, h)
    if long_side <= max_side:
        return image.copy()
    ratio = max_side / long_side
    return image.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.LANCZOS)


class LoadWorker(QThread):
    """后台加载图片 + 读取元信息 + 生成预览底图"""

    ready = Signal(object, object, object)   # (LoadedImage, ImageInfo|None, preview_base|None)
    failed = Signal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self._path = path

    def run(self):
        try:
            loaded = ImageLoader.load(self._path)
        except Exception as e:
            self.failed.emit(str(e))
            return

        info = None
        try:
            info = MetadataReader.read(loaded)
        except Exception:
            info = None

        preview = None
        try:
            preview = make_preview_base(loaded.image)
        except Exception:
            preview = None

        self.ready.emit(loaded, info, preview)


class ExportWorker(QThread):
    """后台渲染全分辨率水印并保存

    exif_mode: "keep" | "strip_gps" | "strip_all"
    max_side:  导出最长边像素，0/None 表示保持原始尺寸（先缩放再加水印）
    """

    done = Signal(str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, cfg: WatermarkConfig, path: str,
                 fmt: str, quality: int, exif_mode: str,
                 max_side: int = 0, parent=None):
        super().__init__(parent)
        self._image = image
        self._cfg = cfg
        self._path = path
        self._fmt = fmt
        self._quality = quality
        self._exif_mode = exif_mode
        self._max_side = max_side

    def run(self):
        try:
            base = self._image
            if self._max_side:
                w, h = base.size
                long_side = max(w, h)
                if long_side > self._max_side:
                    r = self._max_side / long_side
                    base = base.resize(
                        (max(1, int(w * r)), max(1, int(h * r))), Image.LANCZOS)
            out = WatermarkApplier.apply(base, self._cfg)
            ImageLoader.save(
                out, self._path, fmt=self._fmt, quality=self._quality,
                keep_icc=True, keep_exif=self._exif_mode != "strip_all",
                exif_mode=self._exif_mode,
            )
            self.done.emit(self._path)
        except Exception as e:
            self.failed.emit(str(e))
