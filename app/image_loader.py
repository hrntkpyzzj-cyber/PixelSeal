# -*- coding: utf-8 -*-
"""图片格式统一加载模块

支持格式：
- 常见位图: JPG/JPEG, PNG, BMP, TIFF/TIF, WebP, GIF, ICO, TGA
- 现代高效: HEIC/HEIF, AVIF (通过 pillow_heif)
- RAW 相机原生: CR2/CR3, NEF, ARW, RAF, ORF, RW2, PEF, DNG, RWL, SRW (通过 rawpy)
- 图层格式: PSD (Pillow 合并预览)

关键点：保留 ICC Profile、EXIF、色彩空间与原生像素信息。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

from PIL import Image, ImageCms, ImageFile

# 本机处理可信图片：解除 Pillow 默认 8900 万像素「解压炸弹」限制，
# 以支持高像素相机原图、拼接全景等超大图片。
Image.MAX_IMAGE_PIXELS = None
# 部分超大 JPEG 尾部数据不完整时仍尽量解码出可用画面
ImageFile.LOAD_TRUNCATED_IMAGES = True


# 常见位图/现代格式扩展名（由 Pillow + pillow_heif 直接处理）
RASTER_EXTS = {
    "jpg", "jpeg", "png", "bmp", "tif", "tiff",
    "webp", "gif", "ico", "tga",
    "heic", "heif", "avif",
}

# RAW 相机原生格式扩展名（由 rawpy 处理）
RAW_EXTS = {
    "cr2", "cr3", "nef", "arw", "raf",
    "orf", "rw2", "pef", "dng", "rwl", "srw",
}

# PSD 单独处理
LAYER_EXTS = {"psd"}

# 全部支持的导入格式
SUPPORTED_IMPORT_EXTS = sorted(RASTER_EXTS | RAW_EXTS | LAYER_EXTS)

# 可导出格式（无损/常见，保留色彩信息）
SUPPORTED_EXPORT_EXTS = ["jpg", "jpeg", "png", "bmp", "tif", "tiff", "webp", "heic", "avif"]


@dataclass
class LoadedImage:
    """统一加载结果，包含像素数据与原始信息"""
    image: Image.Image          # PIL 图像（已保留 ICC/EXIF）
    source_path: str           # 原始文件路径
    source_ext: str            # 原始扩展名（小写无点）
    is_raw: bool = False       # 是否为 RAW 解码
    raw_thumb: Optional[Image.Image] = None  # RAW 内嵌缩略图
    warnings: list = field(default_factory=list)
    original_size: Optional[tuple] = None  # 缩放前的原始 (宽, 高)

    @property
    def icc_profile(self) -> Optional[bytes]:
        return self.image.info.get("icc_profile")

    @property
    def exif(self) -> Optional[bytes]:
        return self.image.info.get("exif")


class ImageLoader:
    """图片统一加载器"""

    @staticmethod
    def ext_of(path: str) -> str:
        return os.path.splitext(path)[1].lstrip(".").lower()

    @classmethod
    def is_supported(cls, path: str) -> bool:
        return cls.ext_of(path) in SUPPORTED_IMPORT_EXTS

    @classmethod
    def load(cls, path: str, max_side: int = 0) -> LoadedImage:
        """加载图片。

        max_side: >0 时把工作图缩放至最长边不超过该值（用于预览），
                  原始尺寸记录在 original_size，导出时仍可全分辨率重新加载。
        """
        path = os.path.abspath(path)
        ext = cls.ext_of(path)
        if ext not in SUPPORTED_IMPORT_EXTS:
            raise ValueError(f"不支持的图片格式: .{ext}")

        if ext in RAW_EXTS:
            return cls._load_raw(path, ext, max_side)
        if ext in LAYER_EXTS:
            return cls._load_psd(path, ext, max_side)
        return cls._load_raster(path, ext, max_side)

    # ---------- Raster (Pillow + pillow_heif) ----------
    @staticmethod
    def _load_raster(path: str, ext: str, max_side: int = 0) -> LoadedImage:
        # 用 Image.open 保留 ICC/EXIF；不在加载时转 RGB 以保留原生色彩
        image = Image.open(path)
        original_size = image.size
        if max_side and max(original_size) > max_side:
            # JPEG/JPEG2000 支持 draft：直接以低分辨率解码，避免先解码完整巨图。
            # 这一步是超大图能快速导入的关键（一张 2 亿像素 JPEG 只解码 1/8 采样）。
            if ext in {"jpg", "jpeg"}:
                ratio = max(original_size) / max_side
                for factor in (8, 4, 2):
                    if ratio >= factor:
                        try:
                            image.draft("RGB", (
                                max(1, original_size[0] // factor),
                                max(1, original_size[1] // factor),
                            ))
                            break
                        except Exception:
                            pass
            image.load()
            # draft 后仍大于目标时，用 thumbnail 就地缩小（比 resize 少一次全尺寸拷贝）
            if max(image.size) > max_side:
                image.thumbnail((max_side, max_side), Image.LANCZOS)
        else:
            image.load()
        return LoadedImage(
            image=image,
            source_path=path,
            source_ext=ext,
            is_raw=False,
            original_size=original_size,
        )

    # ---------- RAW (rawpy) ----------
    @staticmethod
    def _load_raw(path: str, ext: str, max_side: int = 0) -> LoadedImage:
        try:
            import rawpy  # noqa
            import numpy as np
        except ImportError as e:
            raise RuntimeError("未安装 rawpy，无法读取 RAW 文件。请 pip install rawpy") from e

        with rawpy.imread(path) as raw:
            try:
                sizes = raw.sizes
                original_size = (int(sizes.image_width), int(sizes.image_height))
            except Exception:
                original_size = None
            # 预览模式用 half_size 解码，内存与耗时都大幅下降；导出时走全分辨率
            half = bool(max_side and original_size and max(original_size) > max_side * 2)
            rgb = raw.postprocess(
                use_camera_wb=True,
                output_color=rawpy.ColorSpace.raw,
                output_bps=16,           # 16bit 保留宽容度
                no_auto_bright=True,
                gamma=(1, 1),             # 线性 gamma，保留原生数据
                user_flip=0,              # 不自动翻转
                half_size=half,
            )
            arr = np.asarray(rgb)
            # rawpy 输出为 RGB uint16，Pillow "RGB" 期望 uint8。
            # 整数右移避免整张图 float64 拷贝（大 RAW 可省数 GB 内存）
            if arr.dtype == np.uint16:
                arr = ((arr + 128) >> 8).astype(np.uint8)
            image = Image.fromarray(arr, mode="RGB") if arr.ndim == 3 else Image.fromarray(arr)
            del arr, rgb

        if max_side and max(image.size) > max_side:
            image.thumbnail((max_side, max_side), Image.LANCZOS)

        return LoadedImage(
            image=image,
            source_path=path,
            source_ext=ext,
            is_raw=True,
            original_size=original_size,
        )

    # ---------- PSD ----------
    @staticmethod
    def _load_psd(path: str, ext: str, max_side: int = 0) -> LoadedImage:
        # Pillow 直接打开 PSD 会得到合并后的扁平图
        image = Image.open(path)
        original_size = image.size
        image.load()
        if max_side and max(image.size) > max_side:
            image.thumbnail((max_side, max_side), Image.LANCZOS)
        return LoadedImage(
            image=image,
            source_path=path,
            source_ext=ext,
            is_raw=False,
            original_size=original_size,
        )

    # ---------- 保存（导出）----------
    @classmethod
    def save(cls, image: Image.Image, path: str, fmt: Optional[str] = None,
             quality: int = 95, keep_icc: bool = True, keep_exif: bool = True,
             exif_mode: str = "keep") -> None:
        """保存图像，尽量保留 ICC/EXIF 与色彩空间信息。

        exif_mode: "keep" | "strip_gps" | "strip_all"（strip_all 需配合 keep_exif=False）
        """
        ext = cls.ext_of(path)
        if ext not in SUPPORTED_EXPORT_EXTS:
            raise ValueError(f"不支持的导出格式: .{ext}")

        # BMP 不支持 ICC/EXIF，直接保存
        if ext == "bmp":
            target = image
            if target.mode not in ("RGB", "L"):
                target = target.convert("RGB")
            target.save(path, format="BMP")
            return

        save_kwargs = {}

        # ICC：部分格式不支持，跳过
        if keep_icc and image.info.get("icc_profile"):
            if ext in {"jpg", "jpeg", "png", "tif", "tiff", "webp", "heic", "heif", "avif"}:
                save_kwargs["icc_profile"] = image.info["icc_profile"]

        # EXIF：TIFF 直接跳过（JPEG EXIF 含 IFD 偏移，TIFF 不兼容）
        if keep_exif and image.info.get("exif"):
            if ext in {"jpg", "jpeg"}:
                exif_bytes = image.info["exif"]
                if exif_mode == "strip_gps":
                    try:
                        exif_obj = image.getexif()
                        if 0x8825 in exif_obj:      # GPS IFD pointer
                            del exif_obj[0x8825]
                        if 34853 in exif_obj:       # GPSInfo（部分实现直接挂在主 IFD）
                            del exif_obj[34853]
                        exif_bytes = exif_obj.tobytes()
                    except Exception:
                        exif_bytes = None
                if exif_bytes:
                    save_kwargs["exif"] = exif_bytes

        # 格式特定预处理
        target = image
        if ext in {"jpg", "jpeg"}:
            if target.mode in ("RGBA", "LA", "P"):
                target = target.convert("RGB")
            save_kwargs["quality"] = quality
            save_kwargs["subsampling"] = 0
        elif ext == "webp":
            save_kwargs["quality"] = quality
            save_kwargs["method"] = 6
        elif ext in {"tif", "tiff"}:
            save_kwargs["compression"] = "tiff_lzw"
        elif ext in {"heic", "heif", "avif"}:
            save_kwargs["quality"] = quality

        fmt_map = {"jpg": "JPEG", "jpeg": "JPEG",
                   "tif": "TIFF", "tiff": "TIFF",
                   "heic": "HEIF", "heif": "HEIF", "avif": "AVIF"}
        # 传入的 fmt 也走映射表，避免把 'jpg' 直接当成 PIL format
        if fmt:
            pil_format = fmt_map.get(fmt.lower(), fmt.upper())
        else:
            pil_format = fmt_map.get(ext, ext.upper())
        target.save(path, format=pil_format, **save_kwargs)
