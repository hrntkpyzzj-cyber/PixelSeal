# -*- coding: utf-8 -*-
"""水印调整面板 - 支持文本与图片水印自由组合 + 手动数值输入"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QCheckBox, QComboBox,
    QSlider, QLineEdit, QPushButton, QColorDialog, QHBoxLayout,
    QFrame, QFileDialog, QSpinBox,
)

from ..watermark import WatermarkConfig, Anchor


class SliderSpinBox(QWidget):
    """滑块 + 数字输入框组合，支持手动输入数值"""

    valueChanged = Signal(int)

    def __init__(self, lo: int, hi: int, val: int, parent=None):
        super().__init__(parent)
        self._block = False

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(val)

        self.spin = QSpinBox()
        self.spin.setRange(lo, hi)
        self.spin.setValue(val)
        self.spin.setFixedWidth(52)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.spin, 0)

        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self._block = True
        self.slider.setValue(v)
        self.spin.setValue(v)
        self._block = False

    def _on_slider(self, v: int):
        if not self._block:
            self._block = True
            self.spin.setValue(v)
            self._block = False
            self.valueChanged.emit(v)

    def _on_spin(self, v: int):
        if not self._block:
            self._block = True
            self.slider.setValue(v)
            self._block = False
            self.valueChanged.emit(v)


class WatermarkPanel(QWidget):
    configChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cfg = WatermarkConfig()
        self._suspend = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        title = QLabel("水印调整")
        title.setObjectName("PanelTitle")
        root.addWidget(title)

        # ---- 位置与变换 ----
        _, geo_card = self._section(root, "位置与变换")
        gf = self._form(geo_card)

        self.chk_combined = QCheckBox("组合模式")
        self.chk_combined.setChecked(True)
        self.chk_combined.setToolTip("开启：文本和图片作为一个整体定位\n关闭：各水印独立定位")
        gf.addRow(self.chk_combined)

        # 共享位置（组合模式下使用）
        self.cmb_anchor = QComboBox()
        for a in Anchor:
            self.cmb_anchor.addItem(a.value, a)
        self.s_margin = self._ss(0, 50, int(self._cfg.margin * 100))
        self.s_cx = self._ss(0, 100, int(self._cfg.custom_x * 100))
        self.s_cy = self._ss(0, 100, int(self._cfg.custom_y * 100))
        gf.addRow("位置", self.cmb_anchor)
        gf.addRow("边距(%)", self.s_margin)
        gf.addRow("自定义 X(%)", self.s_cx)
        gf.addRow("自定义 Y(%)", self.s_cy)

        # 独立位置（非组合模式时使用）
        self.cmb_text_anchor = QComboBox()
        for a in Anchor:
            self.cmb_text_anchor.addItem(a.value, a)
        self.s_text_margin = self._ss(0, 50, int(self._cfg.text_margin * 100))
        self.s_text_cx = self._ss(0, 100, int(self._cfg.text_custom_x * 100))
        self.s_text_cy = self._ss(0, 100, int(self._cfg.text_custom_y * 100))
        self.cmb_image_anchor = QComboBox()
        for a in Anchor:
            self.cmb_image_anchor.addItem(a.value, a)
        self.s_image_margin = self._ss(0, 50, int(self._cfg.image_margin * 100))
        self.s_image_cx = self._ss(0, 100, int(self._cfg.image_custom_x * 100))
        self.s_image_cy = self._ss(0, 100, int(self._cfg.image_custom_y * 100))

        gf.addRow("文本位置", self.cmb_text_anchor)
        gf.addRow("文本边距(%)", self.s_text_margin)
        gf.addRow("文本自定义 X(%)", self.s_text_cx)
        gf.addRow("文本自定义 Y(%)", self.s_text_cy)
        gf.addRow("图片位置", self.cmb_image_anchor)
        gf.addRow("图片边距(%)", self.s_image_margin)
        gf.addRow("图片自定义 X(%)", self.s_image_cx)
        gf.addRow("图片自定义 Y(%)", self.s_image_cy)

        # ---- 组合设置 ----
        self.grp_combined, combined_card = self._section(root, "组合设置")
        cf = self._form(combined_card)

        self.cmb_layout = QComboBox()
        self.cmb_layout.addItem("左右布局（图片左+文字右）", "horizontal")
        self.cmb_layout.addItem("上下布局（图片上+文字下）", "vertical")
        self.cmb_layout.setCurrentIndex(0 if self._cfg.combined_layout == "horizontal" else 1)

        self.s_combined_gap = self._ss(0, 50, int(self._cfg.combined_gap * 1000))
        self.s_combined_rotation = self._ss(-180, 180, int(self._cfg.combined_rotation))

        cf.addRow("布局方向", self.cmb_layout)
        cf.addRow("图文间距(‰)", self.s_combined_gap)
        cf.addRow("整体旋转(°)", self.s_combined_rotation)

        # ---- 文本水印 ----
        _, text_card = self._section(root, "文本水印")
        tf = self._form(text_card)

        self.chk_text = QCheckBox("启用文本水印")
        self.chk_text.setChecked(True)
        self.edt_text = QLineEdit(self._cfg.text)
        self.btn_text_color = QPushButton()
        self._set_color_btn(self.btn_text_color, self._cfg.text_color)
        self.chk_text_stroke = QCheckBox("描边")
        self.chk_text_stroke.setChecked(self._cfg.text_stroke)
        self.btn_stroke_color = QPushButton()
        self._set_color_btn(self.btn_stroke_color, self._cfg.text_stroke_color)
        self.s_text_opacity = self._ss(0, 100, int(self._cfg.text_opacity * 100))
        self.s_text_rotation = self._ss(-90, 90, int(self._cfg.text_rotation))
        self.s_text_scale = self._ss(1, 50, int(self._cfg.text_scale * 100))

        tf.addRow(self.chk_text)
        tf.addRow("文本", self.edt_text)
        tf.addRow("颜色", self.btn_text_color)
        tf.addRow(self.chk_text_stroke)
        tf.addRow("描边色", self.btn_stroke_color)
        tf.addRow("透明度(%)", self.s_text_opacity)
        tf.addRow("倾斜(°)", self.s_text_rotation)
        tf.addRow("大小(%)", self.s_text_scale)

        # ---- 图片水印 ----
        _, image_card = self._section(root, "图片水印")
        imf = self._form(image_card)

        self.chk_image = QCheckBox("启用图片水印")
        self.chk_image.setChecked(False)
        self.btn_load_image = QPushButton("导入水印图片…")
        self.lbl_image_path = QLabel("未选择")
        self.lbl_image_path.setObjectName("PathLabel")
        self.lbl_image_path.setWordWrap(True)
        self.s_image_opacity = self._ss(0, 100, int(self._cfg.image_opacity * 100))
        self.s_image_rotation = self._ss(-90, 90, int(self._cfg.image_rotation))
        self.s_image_scale = self._ss(1, 50, int(self._cfg.image_scale * 100))

        imf.addRow(self.chk_image)
        imf.addRow(self.btn_load_image)
        imf.addRow(self.lbl_image_path)
        imf.addRow("透明度(%)", self.s_image_opacity)
        imf.addRow("倾斜(°)", self.s_image_rotation)
        imf.addRow("大小(%)", self.s_image_scale)

        root.addStretch(1)

        # ---- 信号绑定 ----
        self.chk_combined.toggled.connect(self._emit)
        self.chk_combined.toggled.connect(self._update_visibility)
        self.cmb_anchor.currentIndexChanged.connect(self._emit)
        self.s_margin.valueChanged.connect(self._emit)
        self.s_cx.valueChanged.connect(self._emit)
        self.s_cy.valueChanged.connect(self._emit)

        self.cmb_text_anchor.currentIndexChanged.connect(self._emit)
        self.s_text_margin.valueChanged.connect(self._emit)
        self.s_text_cx.valueChanged.connect(self._emit)
        self.s_text_cy.valueChanged.connect(self._emit)
        self.cmb_image_anchor.currentIndexChanged.connect(self._emit)
        self.s_image_margin.valueChanged.connect(self._emit)
        self.s_image_cx.valueChanged.connect(self._emit)
        self.s_image_cy.valueChanged.connect(self._emit)

        self.cmb_layout.currentIndexChanged.connect(self._emit)
        self.s_combined_gap.valueChanged.connect(self._emit)
        self.s_combined_rotation.valueChanged.connect(self._emit)

        self.chk_text.toggled.connect(self._emit)
        self.edt_text.textChanged.connect(self._emit)
        self.chk_text_stroke.toggled.connect(self._emit)
        self.s_text_opacity.valueChanged.connect(self._emit)
        self.s_text_rotation.valueChanged.connect(self._emit)
        self.s_text_scale.valueChanged.connect(self._emit)

        self.chk_image.toggled.connect(self._emit)
        self.s_image_opacity.valueChanged.connect(self._emit)
        self.s_image_rotation.valueChanged.connect(self._emit)
        self.s_image_scale.valueChanged.connect(self._emit)

        self.btn_text_color.clicked.connect(self._pick_text_color)
        self.btn_stroke_color.clicked.connect(self._pick_stroke_color)
        self.btn_load_image.clicked.connect(self._pick_image)

        self.cmb_anchor.currentIndexChanged.connect(self._update_custom_visibility)
        self.cmb_text_anchor.currentIndexChanged.connect(self._update_custom_visibility)
        self.cmb_image_anchor.currentIndexChanged.connect(self._update_custom_visibility)
        self._update_visibility()
        self._update_custom_visibility()
        self._apply_to_cfg()

    # ---------- 构建工具 ----------
    def _section(self, parent_layout, title):
        """iOS 风格分区：小标题 + 白色卡片，返回 (外层容器, 卡片)"""
        wrapper = QWidget()
        v = QVBoxLayout(wrapper)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        hdr = QLabel(title)
        hdr.setObjectName("SectionHeader")
        card = QFrame()
        card.setObjectName("Card")
        v.addWidget(hdr)
        v.addWidget(card)
        parent_layout.addWidget(wrapper)
        return wrapper, card

    def _form(self, card):
        form = QFormLayout(card)
        form.setContentsMargins(14, 6, 14, 6)
        form.setSpacing(8)
        form.setHorizontalSpacing(12)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        return form

    def _ss(self, lo, hi, val) -> SliderSpinBox:
        """创建滑块+SpinBox组合控件"""
        return SliderSpinBox(lo, hi, val)

    def _set_color_btn(self, btn, rgba):
        c = QColor(*rgba[:3])
        btn.setObjectName("ColorSwatch")
        btn.setFixedSize(40, 24)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip("点击选择颜色")
        btn.setStyleSheet(f"QPushButton#ColorSwatch {{ background-color: {c.name()}; }}")

    def _set_path_active(self, active: bool):
        self.lbl_image_path.setProperty("active", active)
        style = self.lbl_image_path.style()
        style.unpolish(self.lbl_image_path)
        style.polish(self.lbl_image_path)

    # ---------- 可见性控制 ----------
    def _update_visibility(self):
        """根据组合模式显示/隐藏对应控件"""
        combined = self.chk_combined.isChecked()
        self.grp_combined.setVisible(combined)

        # 共享位置控件
        self.cmb_anchor.setVisible(True)
        self.s_margin.setVisible(True)

        # 独立位置控件：组合模式下隐藏
        self.cmb_text_anchor.setVisible(not combined)
        self.s_text_margin.setVisible(not combined)
        self.cmb_image_anchor.setVisible(not combined)
        self.s_image_margin.setVisible(not combined)
        self._update_custom_visibility()

    def _update_custom_visibility(self):
        """自定义锚点被选中时显示对应的 X/Y 百分比控件"""
        combined = self.chk_combined.isChecked()
        is_custom = self.cmb_anchor.currentData() is Anchor.CUSTOM
        self.s_cx.setVisible(is_custom)
        self.s_cy.setVisible(is_custom)

        show_text_custom = (not combined
                            and self.cmb_text_anchor.currentData() is Anchor.CUSTOM)
        self.s_text_cx.setVisible(show_text_custom)
        self.s_text_cy.setVisible(show_text_custom)

        show_image_custom = (not combined
                             and self.cmb_image_anchor.currentData() is Anchor.CUSTOM)
        self.s_image_cx.setVisible(show_image_custom)
        self.s_image_cy.setVisible(show_image_custom)

    # ---------- 槽 ----------
    def _pick_text_color(self):
        c = QColorDialog.getColor(QColor(*self._cfg.text_color[:3]))
        if c.isValid():
            self._cfg.text_color = (c.red(), c.green(), c.blue(), self._cfg.text_color[3])
            self._set_color_btn(self.btn_text_color, self._cfg.text_color)
            self.configChanged.emit()

    def _pick_stroke_color(self):
        c = QColorDialog.getColor(QColor(*self._cfg.text_stroke_color[:3]))
        if c.isValid():
            self._cfg.text_stroke_color = (c.red(), c.green(), c.blue(), self._cfg.text_stroke_color[3])
            self._set_color_btn(self.btn_stroke_color, self._cfg.text_stroke_color)
            self.configChanged.emit()

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择水印图片", "",
            "图片 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.gif);;全部 (*.*)"
        )
        if path:
            self._cfg.image_path = path
            self._cfg._wm_image = None
            self.lbl_image_path.setText(path)
            self._set_path_active(True)
            self.configChanged.emit()

    def _emit(self, *_):
        if self._suspend:
            return
        self._apply_to_cfg()
        self.configChanged.emit()

    def _apply_to_cfg(self):
        c = self._cfg
        c.combined_enabled = self.chk_combined.isChecked()
        c.anchor = self.cmb_anchor.currentData()
        c.margin = self.s_margin.value() / 100.0
        c.custom_x = self.s_cx.value() / 100.0
        c.custom_y = self.s_cy.value() / 100.0

        c.text_anchor = self.cmb_text_anchor.currentData()
        c.text_margin = self.s_text_margin.value() / 100.0
        c.text_custom_x = self.s_text_cx.value() / 100.0
        c.text_custom_y = self.s_text_cy.value() / 100.0

        c.image_anchor = self.cmb_image_anchor.currentData()
        c.image_margin = self.s_image_margin.value() / 100.0
        c.image_custom_x = self.s_image_cx.value() / 100.0
        c.image_custom_y = self.s_image_cy.value() / 100.0

        c.combined_layout = self.cmb_layout.currentData()
        c.combined_gap = self.s_combined_gap.value() / 1000.0
        c.combined_rotation = float(self.s_combined_rotation.value())

        c.text_enabled = self.chk_text.isChecked()
        c.text = self.edt_text.text()
        c.text_stroke = self.chk_text_stroke.isChecked()
        c.text_opacity = self.s_text_opacity.value() / 100.0
        c.text_rotation = float(self.s_text_rotation.value())
        c.text_scale = self.s_text_scale.value() / 100.0

        c.image_enabled = self.chk_image.isChecked()
        c.image_opacity = self.s_image_opacity.value() / 100.0
        c.image_rotation = float(self.s_image_rotation.value())
        c.image_scale = self.s_image_scale.value() / 100.0

    # ---------- 公共 ----------
    def config(self) -> WatermarkConfig:
        self._apply_to_cfg()
        return self._cfg.clone()

    def apply_config(self, cfg: WatermarkConfig):
        """把外部配置同步到所有控件（用于恢复持久化配置/加载预设）"""
        self._suspend = True
        try:
            c = cfg
            self.chk_combined.setChecked(c.combined_enabled)
            self._select_anchor(self.cmb_anchor, c.anchor)
            self.s_margin.setValue(int(c.margin * 100))
            self.s_cx.setValue(int(c.custom_x * 100))
            self.s_cy.setValue(int(c.custom_y * 100))

            self._select_anchor(self.cmb_text_anchor, c.text_anchor)
            self.s_text_margin.setValue(int(c.text_margin * 100))
            self.s_text_cx.setValue(int(c.text_custom_x * 100))
            self.s_text_cy.setValue(int(c.text_custom_y * 100))

            self._select_anchor(self.cmb_image_anchor, c.image_anchor)
            self.s_image_margin.setValue(int(c.image_margin * 100))
            self.s_image_cx.setValue(int(c.image_custom_x * 100))
            self.s_image_cy.setValue(int(c.image_custom_y * 100))

            self.cmb_layout.setCurrentIndex(0 if c.combined_layout == "horizontal" else 1)
            self.s_combined_gap.setValue(int(c.combined_gap * 1000))
            self.s_combined_rotation.setValue(int(c.combined_rotation))

            self.chk_text.setChecked(c.text_enabled)
            self.edt_text.setText(c.text)
            self.chk_text_stroke.setChecked(c.text_stroke)
            self.s_text_opacity.setValue(int(c.text_opacity * 100))
            self.s_text_rotation.setValue(int(c.text_rotation))
            self.s_text_scale.setValue(int(c.text_scale * 100))
            if c.text_font_path:
                self._cfg.text_font_path = c.text_font_path

            self.chk_image.setChecked(c.image_enabled)
            self.s_image_opacity.setValue(int(c.image_opacity * 100))
            self.s_image_rotation.setValue(int(c.image_rotation))
            self.s_image_scale.setValue(int(c.image_scale * 100))
            if c.image_path:
                self._cfg.image_path = c.image_path
                self._cfg._wm_image = None
                self.lbl_image_path.setText(c.image_path)
                self._set_path_active(True)

            self._cfg.combined_enabled = c.combined_enabled
            self._update_visibility()
            self._update_custom_visibility()
            self._apply_to_cfg()
        finally:
            self._suspend = False
        self.configChanged.emit()

    @staticmethod
    def _select_anchor(combo: QComboBox, anchor: Anchor):
        idx = combo.findData(anchor)
        if idx >= 0:
            combo.setCurrentIndex(idx)
