# -*- coding: utf-8 -*-
"""批量导出对话框：输出目录 / 格式 / 质量 / EXIF 隐私 / 最长边 / 命名规则"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QComboBox, QLabel,
    QPushButton, QSpinBox, QCheckBox, QDialogButtonBox, QFrame,
    QFileDialog, QLineEdit, QButtonGroup, QRadioButton,
)

from ..image_loader import SUPPORTED_EXPORT_EXTS


_EXPORT_FORMATS = ["jpg", "png", "webp", "tif", "bmp", "heic", "avif"]
_QUALITY_FORMATS = {"jpg", "jpeg", "webp", "heic", "heif", "avif"}

EXIF_MODES = [("保留 EXIF（含拍摄信息）", "keep"),
              ("仅剥离 GPS 位置信息", "strip_gps"),
              ("完全剥离 EXIF", "strip_all")]

NAMING_MODES = [
    ("原名 + _watermarked", "suffix"),
    ("序号前缀_原名", "prefix_seq"),
    ("比例类别_原名", "aspect"),
    ("保持原名", "keep"),
]


class BatchExportDialog(QDialog):
    """批量导出选项"""

    def __init__(self, suggested_dir: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("批量导出")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(8)

        # 输出目录
        dir_row = QHBoxLayout()
        self.edt_out_dir = QLineEdit(suggested_dir)
        self.edt_out_dir.setPlaceholderText("选择导出目录…")
        btn_browse = QPushButton("浏览…")
        btn_browse.clicked.connect(self._pick_dir)
        dir_row.addWidget(self.edt_out_dir, 1)
        dir_row.addWidget(btn_browse)
        form.addRow("输出目录", dir_row)

        # 格式
        self.cmb_format = QComboBox()
        for f in _EXPORT_FORMATS:
            self.cmb_format.addItem(f.upper(), f)
        form.addRow("导出格式", self.cmb_format)

        # 压缩质量（只对有损格式有意义）
        self.spn_quality = QSpinBox()
        self.spn_quality.setRange(1, 100)
        self.spn_quality.setValue(100)
        self.spn_quality.setSuffix(" %")
        self.spn_quality.setToolTip(
            "JPG/WebP/HEIC/AVIF 的压缩质量：默认 100% 为最高画质，95% 也属于高画质；数值越高质量越好、文件越大。\n"
            "PNG/TIF/BMP 是无损格式，不受此项影响（选项会自动变灰）。\n"
            "注意：这不是缩放比例，导出尺寸请在「最长边」设置。"
        )
        form.addRow("图片质量（仅压缩格式）", self.spn_quality)

        self.chk_max_bytes = QCheckBox("限制输出文件大小")
        self.spn_max_bytes = QSpinBox()
        self.spn_max_bytes.setRange(1, 102400)
        self.spn_max_bytes.setValue(20)
        self.spn_max_bytes.setSuffix(" MB")
        size_row = QHBoxLayout()
        size_row.addWidget(self.chk_max_bytes)
        size_row.addWidget(self.spn_max_bytes)
        form.addRow("文件大小上限", size_row)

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

        # 命名规则
        self.cmb_naming = QComboBox()
        for label, key in NAMING_MODES:
            self.cmb_naming.addItem(label, key)
        form.addRow("文件命名", self.cmb_naming)

        # 按比例分组配置说明
        self.chk_per_category = QCheckBox("按画面比例使用各自水印配置\n（未单独配置的比例使用全局配置）")
        self.chk_per_category.setChecked(True)
        self.chk_per_category.setToolTip(
            "勾选后：横图/竖图/方图等各自的水印配置分别应用到对应图片；\n"
            "未在面板中单独设置过的比例，统一使用全局水印配置。"
        )
        form.addRow(self.chk_per_category)

        root.addLayout(form)

        tip = QLabel(
            "关于「图片质量」：默认 100%（最高画质），只控制 JPG/WebP/HEIC/AVIF 的压缩程度，"
            "数值越低文件越小但画质下降。PNG/TIF/BMP 为无损格式，不受影响。"
            "它不是图片缩放比例，要缩小尺寸请设置「最长边」。\n"
            "「文件大小上限」按每张导出图片计算，通过降低有损格式画质尝试达标；"
            "勾选后若选择 PNG/TIF/BMP 等无损格式会直接导出失败，请先关闭该限制。\n"
            "批量导出会从原文件重新加载全分辨率图像，同名文件自动追加序号避免覆盖。"
        )
        tip.setObjectName("PathLabel")
        tip.setWordWrap(True)
        root.addWidget(tip)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("开始导出")
        btns.button(QDialogButtonBox.Cancel).setText("取消")
        btns.accepted.connect(self._validate_and_accept)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

        self.cmb_format.currentIndexChanged.connect(self._update_quality_enabled)
        self.chk_max_bytes.toggled.connect(self.spn_max_bytes.setEnabled)
        self.spn_max_bytes.setEnabled(False)
        self._update_quality_enabled()

    def _update_quality_enabled(self):
        self.spn_quality.setEnabled(self._current_ext() in _QUALITY_FORMATS)

    def _current_ext(self) -> str:
        return self.cmb_format.currentData()

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择导出目录", self.edt_out_dir.text())
        if d:
            self.edt_out_dir.setText(d)

    def _validate_and_accept(self):
        d = self.edt_out_dir.text().strip()
        if not d:
            return
        self.accept()

    def values(self) -> dict:
        mode = EXIF_MODES[self.cmb_exif.currentIndex()][1]
        return {
            "out_dir": self.edt_out_dir.text().strip(),
            "ext": self._current_ext(),
            "quality": self.spn_quality.value(),
            "max_bytes": self.spn_max_bytes.value() * 1024 * 1024 if self.chk_max_bytes.isChecked() else 0,
            "exif_mode": mode,
            "max_side": self.spn_max_side.value(),
            "naming": self.cmb_naming.currentData(),
            "per_category": self.chk_per_category.isChecked(),
        }
