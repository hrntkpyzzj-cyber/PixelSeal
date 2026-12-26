# -*- coding: utf-8 -*-
"""批量加载与导出工作线程

BatchLoadWorker  : 后台加载多张图片，生成缩略图并按画面比例分类
BatchExportWorker: 后台为每张图片渲染全分辨率水印并保存到指定目录
"""
from __future__ import annotations

import gc
import os
from dataclasses import dataclass, field
from typing import Optional, List, Dict

from PIL import Image
from PySide6.QtCore import QThread, Signal

from .image_loader import ImageLoader, LoadedImage
from .aspect_ratio import AspectInfo, classify
from .watermark import WatermarkConfig, WatermarkApplier
from .workers import make_preview_base


THUMB_MAX = 160            # 列表缩略图长边
PREVIEW_MAX = 800          # 加水印预览底图长边
DISPLAY_MAX = 1600         # 列表项中保留的工作图长边（原图查看用）
                           # 超大图只保留这个尺寸，导出时再全分辨率重新加载


@dataclass
class BatchItem:
    """批量列表中的一项"""
    source_path: str
    loaded: Optional[LoadedImage] = None
    aspect: Optional[AspectInfo] = None
    thumb: Optional[Image.Image] = None        # 列表缩略图（小）
    preview_base: Optional[Image.Image] = None  # 预览底图（加水印用）
    error: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.loaded is not None and self.error is None

    @property
    def filename(self) -> str:
        return os.path.basename(self.source_path)


class BatchLoadWorker(QThread):
    """批量加载图片：逐张加载、生成缩略图与预览底图、判定画面比例

    通过 progress 信号把已完成的 BatchItem 增量发回主线程，
    通过 finished_all 发送全部条目列表。
    """

    progress = Signal(object)     # BatchItem
    finished_all = Signal(object)  # list[BatchItem]
    failed = Signal(str, str)     # (path, message)

    def __init__(self, paths: List[str], parent=None):
        super().__init__(parent)
        self._paths = list(paths)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        items: List[BatchItem] = []
        for p in self._paths:
            if self._cancelled:
                break
            item = BatchItem(source_path=p)
            try:
                # 只加载显示尺寸的工作图，避免把多张超大原图同时塞进内存
                loaded = ImageLoader.load(p, max_side=DISPLAY_MAX)
                item.loaded = loaded
                w, h = loaded.original_size or loaded.image.size
                item.aspect = classify(w, h)
                # 缩略图直接从工作图生成，不再对原尺寸图做第二次缩放
                try:
                    item.thumb = _make_thumb(loaded.image)
                except Exception:
                    item.thumb = None
                try:
                    item.preview_base = make_preview_base(loaded.image, PREVIEW_MAX)
                except Exception:
                    item.preview_base = None
            except Exception as e:
                item.error = _friendly_error(p, e)
                self.failed.emit(p, item.error)
            items.append(item)
            self.progress.emit(item)
        self.finished_all.emit(items)


def _friendly_error(path: str, exc: Exception) -> str:
    """把底层异常翻译成用户能看懂的提示"""
    name = os.path.basename(path)
    msg = str(exc)
    if isinstance(exc, MemoryError) or "memory" in msg.lower() or "Cannot allocate" in msg:
        return f"{name}：图片过大，内存不足。可在导出时设置「最长边」缩小后重试。"
    if "decompression bomb" in msg.lower():
        return f"{name}：图片像素超出处理上限，请缩小后重试。"
    if "truncated" in msg.lower() or "cannot identify" in msg.lower():
        return f"{name}：文件损坏或格式不受支持。"
    return f"{name}：{msg}"


def _make_thumb(image: Image.Image, max_side: int = THUMB_MAX) -> Image.Image:
    """从工作图生成列表缩略图，就地缩放避免额外的大图拷贝"""
    if max(image.size) <= max_side:
        thumb = image.copy()
    else:
        thumb = image.copy()
        thumb.thumbnail((max_side, max_side), Image.LANCZOS)
    if thumb.mode not in ("RGB", "RGBA"):
        thumb = thumb.convert("RGB")
    return thumb


class BatchExportWorker(QThread):
    """批量导出：为每张图片应用对应比例的水印配置并保存

    cfg_by_category: {category_key(str): WatermarkConfig}
    default_cfg:     未命中比例分组时的兜底配置
    若 cfg_by_category 为空，则所有图片使用 default_cfg
    """

    progress = Signal(int, int, str)   # (index, total, out_path)
    item_failed = Signal(int, str)     # (index, message)
    finished_all = Signal(int, int)     # (success_count, fail_count)

    def __init__(self, items: List[BatchItem],
                 cfg_by_category: Dict[str, WatermarkConfig],
                 default_cfg: WatermarkConfig,
                 out_dir: str,
                 fmt: str,
                 quality: int,
                 exif_mode: str,
                 max_side: int,
                 naming: str,
                 max_bytes: int = 0,
                 parent=None):
        super().__init__(parent)
        self._items = list(items)
        self._cfg_by = dict(cfg_by_category) if cfg_by_category else {}
        self._default_cfg = default_cfg
        self._out_dir = out_dir
        self._fmt = fmt
        self._quality = quality
        self._exif_mode = exif_mode
        self._max_side = max_side
        self._naming = naming
        self._max_bytes = max_bytes
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def _cfg_for(self, item: BatchItem) -> WatermarkConfig:
        if item.aspect is not None:
            key = item.aspect.category.key
            if key in self._cfg_by:
                return self._cfg_by[key]
        return self._default_cfg

    def _out_path(self, item: BatchItem, index: int) -> str:
        base = os.path.splitext(os.path.basename(item.source_path))[0]
        seq = index + 1
        if self._naming == "suffix":
            name = f"{base}_watermarked.{self._fmt}"
        elif self._naming == "prefix_seq":
            name = f"{seq:03d}_{base}.{self._fmt}"
        elif self._naming == "aspect":
            cat = item.aspect.category.key if item.aspect else "img"
            name = f"{cat}_{base}.{self._fmt}"
        else:
            name = f"{base}.{self._fmt}"
        return os.path.join(self._out_dir, name)

    def run(self):
        os.makedirs(self._out_dir, exist_ok=True)
        total = len(self._items)
        ok = 0
        fail = 0
        for i, item in enumerate(self._items):
            if self._cancelled:
                break
            if not item.ok or item.loaded is None:
                fail += 1
                self.item_failed.emit(i, item.error or "未加载")
                continue
            loaded = None
            out = None
            try:
                # 逐张从原文件重新加载全分辨率图：列表里只留显示尺寸的图，
                # 内存占用与图片总数无关；max_side 让 JPEG 可直接低采样解码。
                loaded = ImageLoader.load(item.source_path, max_side=self._max_side)
                base = loaded.image
                cfg = self._cfg_for(item)
                out = WatermarkApplier.apply(base, cfg)
                out_path = _unique_path(self._out_path(item, i))
                quality = self._quality
                while True:
                    ImageLoader.save(
                        out, out_path, fmt=self._fmt, quality=quality,
                        keep_icc=True, keep_exif=self._exif_mode != "strip_all",
                        exif_mode=self._exif_mode,
                    )
                    if not self._max_bytes or os.path.getsize(out_path) <= self._max_bytes:
                        break
                    if self._fmt not in {"jpg", "jpeg", "webp", "heic", "avif"} or quality <= 10:
                        os.remove(out_path)
                        raise ValueError("无法在当前格式和尺寸下满足文件大小上限")
                    quality = max(10, quality - 5)
                ok += 1
                self.progress.emit(i, total, out_path)
            except Exception as e:
                fail += 1
                self.item_failed.emit(i, _friendly_error(item.source_path, e))
            finally:
                # 主动释放大图内存，避免连续导出超大图时累积
                del out, loaded
                gc.collect()
        self.finished_all.emit(ok, fail)


def _unique_path(path: str) -> str:
    """若路径已存在，追加 _2/_3 ... 避免覆盖"""
    if not os.path.exists(path):
        return path
    root, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{root}_{n}{ext}"):
        n += 1
    return f"{root}_{n}{ext}"
