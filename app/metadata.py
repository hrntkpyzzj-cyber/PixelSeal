# -*- coding: utf-8 -*-
"""图片元信息读取模块

读取并分组展示：
- 文件信息：路径、大小、格式
- 图像信息：尺寸、模式、色彩深度、通道数、DPI、像素总数
- 色彩信息：色彩空间、ICC Profile 描述
- EXIF 拍摄信息：相机/镜头/曝光参数/焦距/白平衡/闪光/GPS
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional

from PIL import Image, ImageCms
from PIL.ExifTags import TAGS, GPSTAGS

from .image_loader import LoadedImage, ImageLoader


@dataclass
class InfoGroup:
    title: str
    items: list = field(default_factory=list)  # [(key, value), ...]

    def add(self, key: str, value: Any):
        if value is None or value == "" or value == 0 and key.startswith("未知"):
            return
        self.items.append((key, value))


@dataclass
class ImageInfo:
    groups: list  # list[InfoGroup]

    def as_flat(self) -> list:
        return [(g.title, k, v) for g in self.groups for k, v in g.items]


class MetadataReader:
    """统一读取图片元信息"""

    # EXIF 标签的中文名映射（常用项）
    EXIF_CN = {
        "Make": "相机制造商",
        "Model": "相机型号",
        "LensModel": "镜头型号",
        "LensMake": "镜头制造商",
        "BodySerialNumber": "相机序列号",
        "DateTimeOriginal": "拍摄时间",
        "DateTimeDigitized": "数字化时间",
        "ExposureTime": "曝光时间",
        "FNumber": "光圈值",
        "ISOSpeedRatings": "ISO 感光度",
        "FocalLength": "焦距(mm)",
        "FocalLengthIn35mmFilm": "35mm 等效焦距",
        "MaxApertureValue": "最大光圈",
        "Flash": "闪光灯",
        "WhiteBalance": "白平衡",
        "MeteringMode": "测光模式",
        "ExposureMode": "曝光模式",
        "ExposureBiasValue": "曝光补偿",
        "ExposureProgram": "拍摄程序",
        "SceneCaptureType": "场景类型",
        "Contrast": "对比度",
        "Saturation": "饱和度",
        "Sharpness": "锐度",
        "GPSInfo": "GPS 位置",
        "Orientation": "方向",
        "Software": "软件",
        "Artist": "作者",
        "Copyright": "版权",
    }

    @classmethod
    def read(cls, loaded: LoadedImage) -> ImageInfo:
        groups: list = []
        groups.append(cls._file_group(loaded))
        groups.append(cls._image_group(loaded))
        groups.append(cls._color_group(loaded))
        groups.append(cls._exif_group(loaded))
        return ImageInfo(groups=groups)

    # ---------- 文件信息 ----------
    @staticmethod
    def _file_group(loaded: LoadedImage) -> InfoGroup:
        g = InfoGroup("文件信息")
        path = loaded.source_path
        size = os.path.getsize(path) if os.path.exists(path) else 0
        g.add("文件路径", path)
        g.add("文件大小", cls_fmt_size(size))
        g.add("文件格式", loaded.source_ext.upper())
        g.add("是否 RAW", "是" if loaded.is_raw else "否")
        return g

    # ---------- 图像信息 ----------
    @staticmethod
    def _image_group(loaded: LoadedImage) -> InfoGroup:
        g = InfoGroup("图像信息")
        img = loaded.image
        w, h = img.size
        g.add("宽度(像素)", w)
        g.add("高度(像素)", h)
        g.add("像素总数", f"{w * h:,}")
        g.add("图像模式", img.mode)
        g.add("色彩深度", cls_bit_depth(img))
        g.add("通道数", len(img.getbands()))
        g.add("通道类型", "/".join(img.getbands()))

        dpi = img.info.get("dpi")
        if dpi:
            try:
                dx = float(dpi[0])
                dy = float(dpi[1])
                g.add("DPI", f"{dx:.0f} × {dy:.0f}")
            except Exception:
                g.add("DPI", str(dpi))

        # 方向（EXIF Orientation）
        try:
            exif = img.getexif()
            if exif and 274 in exif:
                g.add("EXIF 方向", cls_orientation_name(exif[274]))
        except Exception:
            pass
        return g

    # ---------- 色彩信息 ----------
    @staticmethod
    def _color_group(loaded: LoadedImage) -> InfoGroup:
        g = InfoGroup("色彩信息")
        img = loaded.image
        icc = img.info.get("icc_profile")
        g.add("色彩空间", cls_color_space(img))
        g.add("ICC Profile", "有" if icc else "无")
        if icc:
            desc = cls_icc_desc(icc)
            if desc:
                if desc.get("name"):
                    g.add("ICC 名称", desc["name"])
                if desc.get("manufacturer"):
                    g.add("ICC 制造商", desc["manufacturer"])
                if desc.get("model"):
                    g.add("ICC 型号", desc["model"])
            g.add("ICC 字节大小", f"{len(icc):,} B")
        # 估算 gamma（ICC 无法直接读，标记为未知）
        g.add("Gamma", "原生（未转换）")
        return g

    # ---------- 安全工具 ----------
    @staticmethod
    def _safe_str(value) -> str:
        """安全地将任何值转为字符串，捕获所有异常（含 Pillow IFDRational bug）"""
        try:
            return str(value)
        except Exception:
            pass
        try:
            return repr(value)
        except Exception:
            return "<?>"

    @staticmethod
    def _normalize_value(value):
        """将 Pillow IFDRational 等特殊类型转换为 tuple/float，避免 _format_ 崩溃"""
        # 检测 IFDRational / Fraction 子类 (Pillow 的 IFDRational 是 fractions.Fraction 的子类)
        from fractions import Fraction
        if isinstance(value, Fraction):
            try:
                n = int(value.numerator)
                d = int(value.denominator)
                if d != 0:
                    return (n, d)
            except Exception:
                pass
            try:
                return float(value)
            except Exception:
                return MetadataReader._safe_str(value)
        # bytes -> hex 简写
        if isinstance(value, bytes):
            try:
                return value.hex()[:64] + ("…" if len(value) > 64 else "")
            except Exception:
                return f"<{len(value)} bytes>"
        return value

    # ---------- EXIF ----------
    @classmethod
    def _exif_group(cls, loaded: LoadedImage) -> InfoGroup:
        g = InfoGroup("EXIF 拍摄信息")
        img = loaded.image

        # 优先从 Pillow 取（常见格式）
        exif_data = {}
        try:
            exif = img.getexif()
            if exif:
                for tag_id, value in exif.items():
                    try:
                        name = TAGS.get(tag_id, tag_id)
                        exif_data[name] = cls._normalize_value(value)
                    except Exception:
                        continue
                # IFD0/ExifIFD 合并
                try:
                    ifd = exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {}
                    for tag_id, value in ifd.items():
                        try:
                            name = TAGS.get(tag_id, tag_id)
                            norm = cls._normalize_value(value)
                            if name not in exif_data:
                                exif_data[name] = norm
                        except Exception:
                            continue
                except Exception:
                    pass
        except Exception:
            pass

        # RAW / HEIC 可能 Pillow 取不到，用 exifread 兜底
        if not exif_data and loaded.is_raw:
            try:
                import exifread
                with open(loaded.source_path, "rb") as f:
                    tags = exifread.process_file(f, details=False)
                for k, v in tags.items():
                    try:
                        if k.startswith("JPEG") or k.startswith("Thumbnail"):
                            continue
                        name = k.split(" ", 1)[1] if " " in k else k
                        exif_data[name] = cls._safe_str(v)
                    except Exception:
                        continue
            except Exception:
                pass

        if not exif_data:
            g.add("提示", "未检测到 EXIF 信息")
            return g

        # 按中文映射顺序输出
        ordered = []
        for en, cn in cls.EXIF_CN.items():
            try:
                if en in exif_data:
                    ordered.append((cn, cls.fmt_value(en, exif_data[en], exif_data)))
            except Exception:
                ordered.append((cn, cls._safe_str(exif_data.get(en, "?"))))
        # 未映射项追加到末尾
        mapped = set(cls.EXIF_CN.keys())
        for k, v in exif_data.items():
            try:
                if k not in mapped and not isinstance(k, int):
                    ordered.append((k, cls._safe_str(v)))
            except Exception:
                continue
        for k, v in ordered:
            g.add(k, v)
        return g

    # ---------- 值格式化 ----------
    @classmethod
    def fmt_value(cls, name: str, value, all_data: dict) -> str:
        try:
            if name == "ExposureTime":
                if isinstance(value, tuple):
                    if value[0] and value[1]:
                        return f"1/{int(round(value[1]/value[0]))}"
                    return f"{value[0]}/{value[1]}"
                if isinstance(value, (int, float)):
                    if value != 0:
                        return f"1/{int(round(1/value))}"
                return cls._safe_str(value)
            if name == "FNumber":
                if isinstance(value, tuple) and len(value) >= 2:
                    if value[0] and value[1]:
                        return f"f/{value[0]/value[1]:.1f}"
                    return f"f/{value[0]}/{value[1]}"
                if isinstance(value, (int, float)):
                    return f"f/{float(value):.1f}"
                return cls._safe_str(value)
            if name in ("FocalLength", "FocalLengthIn35mmFilm"):
                if isinstance(value, tuple) and len(value) >= 2:
                    if value[0] and value[1]:
                        return f"{value[0]/value[1]:.1f} mm"
                    return f"{value[0]}/{value[1]} mm"
                if isinstance(value, (int, float)):
                    return f"{float(value):.1f} mm"
                return cls._safe_str(value)
            if name == "ISOSpeedRatings":
                return f"ISO {value}"
            if name == "Flash":
                return cls_flash_name(value)
            if name == "WhiteBalance":
                return "自动" if value == 0 else "手动"
            if name == "MeteringMode":
                return cls_metering_name(value)
            if name == "ExposureMode":
                return cls_exposure_mode(value)
            if name == "ExposureProgram":
                return cls_exposure_program(value)
            if name == "ExposureBiasValue":
                if isinstance(value, tuple) and len(value) >= 2:
                    if value[0] and value[1]:
                        return f"{value[0]/value[1]:+.2f} EV"
                    return f"{value[0]}/{value[1]} EV"
                if isinstance(value, (int, float)):
                    return f"{float(value):+.2f} EV"
                return cls._safe_str(value)
            if name == "GPSInfo":
                return cls_gps_str(value)
            if name == "Orientation":
                return cls_orientation_name(value)
        except Exception:
            pass
        return cls._safe_str(value)


# ---------- 辅助函数 ----------
def cls_fmt_size(num: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if num < 1024:
            return f"{num:.2f} {unit}"
        num /= 1024
    return f"{num:.2f} TB"


def cls_bit_depth(img: Image.Image) -> str:
    mode = img.mode
    if mode in ("I;16", "I;16B", "I;16L"):
        return "16 bit"
    if mode == "I":
        return "32 bit (整数)"
    if mode == "F":
        return "32 bit (浮点)"
    if mode in ("RGB", "RGBA", "CMYK"):
        return "8 bit/通道"
    if mode in ("L", "P", "1", "LA"):
        return "8 bit"
    return f"未知 ({mode})"


def cls_color_space(img: Image.Image) -> str:
    """从 ICC 或 EXIF ColorSpace 字段推断色彩空间"""
    icc = img.info.get("icc_profile")
    if icc:
        desc = cls_icc_desc(icc)
        if desc and desc.get("name"):
            return desc["name"]
        return "ICC Profile（自定义）"
    try:
        exif = img.getexif()
        if exif and 40961 in exif:
            v = exif[40961]
            if v == 1:
                return "sRGB"
            if v == 2:
                return "Adobe RGB"
            if v == 0xFFFF:
                return "未校准"
            return f"未知({v})"
    except Exception:
        pass
    return "未校准 (sRGB 假定)"


def cls_icc_desc(icc: bytes) -> Optional[dict]:
    """解析 ICC Profile，返回名称等信息"""
    try:
        profile = ImageCms.getOpenProfile(io_bytes(icc))
    except Exception:
        return None
    desc: dict = {}
    # ImageCmsProfile 直接属性
    name = ""
    for attr in ("product_name", "product_description"):
        v = getattr(profile, attr, None)
        if v:
            v = str(v).strip()
            if v and v != "\x00" * len(v):
                name = v
                break
    # product_info 字典
    pi = getattr(profile, "product_info", None)
    if isinstance(pi, dict):
        if pi.get("manufacturer"):
            desc["manufacturer"] = pi["manufacturer"]
        if pi.get("model"):
            desc["model"] = pi["model"]
            if not name:
                name = pi["model"]
    if name:
        desc["name"] = name
    return desc or None


def io_bytes(b: bytes):
    import io
    return io.BytesIO(b)


def cls_flash_name(v) -> str:
    try:
        v = int(v)
    except Exception:
        return str(v)
    if v == 0:
        return "未闪光"
    if v == 1:
        return "已闪光"
    if v == 16:
        return "关闭"
    if v == 24:
        return "自动关闭"
    if v == 25:
        return "自动闪光"
    if v == 29:
        return "自动闪光(无返回光)"
    if v == 32:
        return "闪光不可用"
    return f"代码 {v}"


_METERING = {0: "未知", 1: "平均测光", 2: "中央重点", 3: "点测光",
             4: "多点测光", 5: "分区测光", 6: "局部测光",
             255: "其他"}


def cls_metering_name(v) -> str:
    try:
        return _METERING.get(int(v), str(v))
    except Exception:
        return str(v)


_EXP_MODE = {0: "自动曝光", 1: "手动", 2: "自动包围"}


def cls_exposure_mode(v) -> str:
    try:
        return _EXP_MODE.get(int(v), str(v))
    except Exception:
        return str(v)


_EXP_PROG = {0: "未定义", 1: "手动", 2: "程序自动", 3: "光圈优先",
             4: "快门优先", 5: "创作程序", 6: "运动模式",
             7: "人像模式", 8: "风景模式"}


def cls_exposure_program(v) -> str:
    try:
        return _EXP_PROG.get(int(v), str(v))
    except Exception:
        return str(v)


_ORI = {1: "正常", 2: "水平翻转", 3: "180°旋转", 4: "垂直翻转",
        5: "顺时针 90°+翻转", 6: "顺时针 90°", 7: "逆时针 90°+翻转",
        8: "逆时针 90°"}


def cls_orientation_name(v) -> str:
    try:
        return _ORI.get(int(v), str(v))
    except Exception:
        return str(v)


def cls_gps_str(gps) -> str:
    try:
        if isinstance(gps, dict):
            def dms(d):
                if isinstance(d, tuple) and len(d) == 3:
                    return d[0] + d[1] / 60 + (d[2] if isinstance(d[2], float) else 0) / 3600
                return d
            lat = dms(gps.get(2))
            lon = dms(gps.get(4))
            lat_ref = gps.get(1, "N")
            lon_ref = gps.get(3, "E")
            if lat and lon:
                return f"{lat_ref} {lat:.6f}, {lon_ref} {lon:.6f}"
        return str(gps)
    except Exception:
        return str(gps)
