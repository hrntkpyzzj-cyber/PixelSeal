# -*- coding: utf-8 -*-
"""导出选项对话框：格式 / 质量 / EXIF 隐私 / 缩放"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QComboBox, QLabel,
    QCheckBox, QSpinBox, QDialogButtonBox, QFrame,
)

from ..image_loader import SUPPORTED_EXPORT_EXTS

# 对外展示的导出格式（合并 jpg/jpeg、tif/tiff 别名）
_EXPORT_FORMATS = ["jpg", "png", "webp", "tif", "bmp", "heic", "avif"]
_QUALITY_FORMATS = {"jpg", "jpeg", "webp", "heic", "heif", "avif"}

EXIF_MODES = [("保留 EXIF（含拍摄信息）", "keep"),
              ("仅剥离 GPS 位置信息", "strip_gps"),
              ("完全剥离 EXIF", "strip_all")]


class ExportDialog(QDialog):
    """收集导出选项，确定后通过 values() 获取"""

    def __init__(self, default_ext: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("导出选项")
        self.setMinimumWidth(360)

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(8)

        # 格式
        self.cmb_format = QComboBox()
        for f in _EXPORT_FORMATS:
            self.cmb_format.addItem(f.upper(), f)
        if default_ext in ("jpeg",):
            default_ext = "jpg"
        if default_ext in ("tiff",):
            default_ext = "tif"
        idx = _EXPORT_FORMATS.index(default_ext) if default_ext in _EXPORT_FORMATS else 0
        self.cmb_format.setCurrentIndex(idx)
        form.addRow("导出格式", self.cmb_format)

        # 压缩质量（只对有损格式有意义）
        self.sld_quality = QSpinBox()
        self.sld_quality.setRange(1, 100)
        self.sld_quality.setValue(100)
        self.sld_quality.setSuffix(" %")
        self.sld_quality.setToolTip(
            "JPG/WebP/HEIC/AVIF 的压缩质量：默认 100% 为最高画质，95% 也属于高画质；数值越高质量越好、文件越大。\n"
            "PNG/TIF/BMP 是无损格式，不受此项影响（选项会自动变灰）。\n"
            "注意：这不是缩放比例，导出尺寸请在「最长边」设置。"
        )
        form.addRow("图片质量（仅压缩格式）", self.sld_quality)

        # EXIF 处理
        self.cmb_exif = QComboBox()
        for label, _mode in EXIF_MODES:
            self.cmb_exif.addItem(label)
        form.addRow("EXIF 隐私", self.cmb_exif)

        # 最长边
        self.spn_max_side = QSpinBox()
        self.spn_max_side.setRange(0, 30000)
        self.spn_max_side.setValue(0)
        self.spn_max_side.setSpecialValueText("原始尺寸")
        self.spn_max_side.setSuffix(" px")
        form.addRow("最长边", self.spn_max_side)

        root.addLayout(form)

        tip = QLabel(
            "关于「图片质量」：默认 100%（最高画质），只控制 JPG/WebP/HEIC/AVIF 的压缩程度；"
            "PNG/TIF/BMP 无损格式不受影响，也不是缩放比例（缩放请设「最长边」）。\n"
            "提示：剥离 EXIF 会同时移除 GPS 位置等隐私信息；保留 EXIF 可维持版权与拍摄参数。"
        )
        tip.setObjectName("PathLabel")
        tip.setWordWrap(True)
        root.addWidget(tip)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("导出")
        btns.button(QDialogButtonBox.Cancel).setText("取消")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

        self.cmb_format.currentIndexChanged.connect(self._update_quality_enabled)
        self._update_quality_enabled()

    def _update_quality_enabled(self):
        self.sld_quality.setEnabled(self._current_ext() in _QUALITY_FORMATS)

    def _current_ext(self) -> str:
        return self.cmb_format.currentData()

    def values(self) -> dict:
        mode = EXIF_MODES[self.cmb_exif.currentIndex()][1]
        return {
            "ext": self._current_ext(),
            "quality": self.sld_quality.value(),
            "exif_mode": mode,
            "max_side": self.spn_max_side.value(),
        }
