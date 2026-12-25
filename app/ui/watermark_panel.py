# -*- coding: utf-8 -*-
"""水印调整面板 - 支持文本与图片水印自由组合 + 手动数值输入

支持两种配置模式：
- 全局模式：所有图片共用一份水印配置
- 按比例分组模式：为横图/竖图/方图/宽屏/长图分别保存独立配置，
  导出时根据每张图片的画面比例应用对应配置

界面精简：每个分区可折叠；成对参数（X/Y、倾斜/大小、间距/旋转）
合并到同一行；不减少任何可调整内容。
"""
from __future__ import annotations

from typing import Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QCheckBox, QComboBox,
    QSlider, QLineEdit, QPushButton, QColorDialog, QHBoxLayout,
    QFrame, QFileDialog, QSpinBox, QToolButton,
)

from ..watermark import WatermarkConfig, Anchor
from ..aspect_ratio import AspectCategory, ALL_CATEGORIES

GLOBAL_KEY = "global"

IMAGE_SHAPES = [
    ("原图", "original"),
    ("正方形", "square"),
    ("圆形", "circle"),
    ("圆角方形", "rounded"),
]


def _spin_width(lo: int, hi: int, fm) -> int:
    """根据取值范围计算 SpinBox 所需宽度（QSS padding + 上下按钮 + 余量）"""
    digits = max(len(str(abs(lo))), len(str(abs(hi))))
    if lo < 0 or hi < 0:
        digits += 1  # 负号
    text_w = fm.horizontalAdvance("9" * digits)
    return max(64, text_w + 46)


class SliderSpinBox(QWidget):
    """滑块 + 数字输入框组合，支持手动输入数值"""

    valueChanged = Signal(int)

    def __init__(self, lo: int, hi: int, val: int, compact: bool = False, parent=None):
        super().__init__(parent)
        self._block = False

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(val)

        self.spin = QSpinBox()
        self.spin.setRange(lo, hi)
        self.spin.setValue(val)
        self.spin.setAlignment(Qt.AlignCenter)
        # 宽度按最大值位数自适应，避免数字显示不全
        self.spin.setFixedWidth(_spin_width(lo, hi, self.spin.fontMetrics()))

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        if compact:
            # 紧凑模式：滑块隐藏，仅保留数字输入框（用于并排放置的次要参数）
            lay.addWidget(self.spin, 1)
            self.slider.setVisible(False)
        else:
            lay.addWidget(self.slider, 1)
            lay.addWidget(self.spin, 0)

        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)
        # 输入框编辑结束（回车/失焦）才对外通知，避免打字过程中频繁触发
        self.spin.editingFinished.connect(self._on_spin_editing_finished)

    def value(self) -> int:
        return self.spin.value()

    def setValue(self, v: int):
        self._block = True
        self.slider.setValue(v)
        self.spin.setValue(v)
        self._block = False

    def _on_slider(self, v: int):
        # 滑块拖动：实时联动 spin 并对外通知
        if self._block:
            return
        self._block = True
        self.spin.setValue(v)
        self._block = False
        self.valueChanged.emit(v)

    def _on_spin(self, v: int):
        # 输入框打字过程：只联动滑块，不对外通知，避免中间值跳动
        if self._block:
            return
        self._block = True
        self.slider.setValue(v)
        self._block = False

    def _on_spin_editing_finished(self):
        # 回车或失焦时，把最终值对外通知一次
        v = self.spin.value()
        if self.slider.value() != v:
            self._block = True
            self.slider.setValue(v)
            self._block = False
        self.valueChanged.emit(v)


class CollapsibleSection(QWidget):
    """可折叠分区：点击标题切换内容显示，不减少任何控件"""

    toggled = Signal(bool)

    def __init__(self, title: str, expanded: bool = True, parent=None):
        super().__init__(parent)
        self._title = title

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)

        self.header = QToolButton()
        self.header.setObjectName("SectionHeaderBtn")
        self.header.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setCursor(Qt.PointingHandCursor)
        self._sync_text()

        self.content = QFrame()
        self.content.setObjectName("Card")

        v.addWidget(self.header)
        v.addWidget(self.content)

        self.header.toggled.connect(self._on_toggle)
        self.content.setVisible(expanded)

    def _sync_text(self):
        arrow = "\u25BE " if self.header.isChecked() else "\u25B8 "  # ▾ / ▸
        self.header.setText(arrow + self._title)

    def _on_toggle(self, on: bool):
        self.content.setVisible(on)
        self._sync_text()
        self.toggled.emit(on)

    def set_expanded(self, on: bool):
        self.header.setChecked(on)


class WatermarkPanel(QWidget):
    configChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # 各比例的独立配置；global 为全局默认
        self._configs: dict[str, WatermarkConfig] = {GLOBAL_KEY: WatermarkConfig()}
        self._active_key = GLOBAL_KEY
        self._per_category = False
        self._suspend = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        title = QLabel("水印调整")
        title.setObjectName("PanelTitle")
        root.addWidget(title)

        # ---- 配置范围 ----
        _, scope_card = self._section(root, "配置范围", expanded=True)
        sf = self._form(scope_card)
        self.chk_per_category = QCheckBox("按画面比例分组配置")
        self.chk_per_category.setToolTip(
            "开启后可为横图/竖图/方图等分别设置水印参数；\n"
            "关闭则所有图片共用一份全局配置。"
        )
        self.cmb_scope = QComboBox()
        self.cmb_scope.addItem("全局（所有图片）", GLOBAL_KEY)
        self.btn_reset = QPushButton("重置当前配置")
        self.btn_reset.setToolTip("把当前这份配置恢复成默认值（旋转归零、位置复位）")
        sf.addRow(self.chk_per_category)
        sf.addRow("当前编辑", self.cmb_scope)
        sf.addRow("", self.btn_reset)
        self.chk_per_category.toggled.connect(self._on_per_category_toggled)
        self.cmb_scope.currentIndexChanged.connect(self._on_scope_changed)
        self.btn_reset.clicked.connect(self._reset_active)

        # ---- 位置与变换 ----
        self.sec_position, geo_card = self._section(root, "位置与变换", expanded=True)
        gf = self._form(geo_card)
        self._geo_form = gf

        self.chk_combined = QCheckBox("图文合成一体")
        self.chk_combined.setChecked(True)
        self.chk_combined.setToolTip(
            "勾选：文本+图片合成一个整体，统一调位置和旋转（不会各自歪斜）。\n"
            "不勾选：文本和图片各自独立定位、独立旋转。"
        )
        gf.addRow(self.chk_combined)

        self.cmb_anchor = QComboBox()
        for a in Anchor:
            self.cmb_anchor.addItem(a.value, a)
        gf.addRow("位置", self.cmb_anchor)

        self.s_margin = self._ss(0, 50, int(self._cfg.margin * 100))
        gf.addRow("边距(%)", self.s_margin)

        # 自定义 X/Y 并排一行
        self.row_custom = QWidget()
        rl = QHBoxLayout(self.row_custom)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        self.s_cx = self._ss(0, 100, int(self._cfg.custom_x * 100), compact=True)
        self.s_cy = self._ss(0, 100, int(self._cfg.custom_y * 100), compact=True)
        rl.addWidget(QLabel("X"), 0)
        rl.addWidget(self.s_cx, 1)
        rl.addWidget(QLabel("Y"), 0)
        rl.addWidget(self.s_cy, 1)
        gf.addRow("自定义 X/Y(%)", self.row_custom)

        # 独立定位控件（非组合模式时使用）
        self.cmb_text_anchor = QComboBox()
        for a in Anchor:
            self.cmb_text_anchor.addItem(a.value, a)
        self.s_text_margin = self._ss(0, 50, int(self._cfg.text_margin * 100))
        self.row_text_custom = QWidget()
        rtl = QHBoxLayout(self.row_text_custom)
        rtl.setContentsMargins(0, 0, 0, 0)
        rtl.setSpacing(6)
        self.s_text_cx = self._ss(0, 100, int(self._cfg.text_custom_x * 100), compact=True)
        self.s_text_cy = self._ss(0, 100, int(self._cfg.text_custom_y * 100), compact=True)
        rtl.addWidget(QLabel("X"), 0)
        rtl.addWidget(self.s_text_cx, 1)
        rtl.addWidget(QLabel("Y"), 0)
        rtl.addWidget(self.s_text_cy, 1)

        self.cmb_image_anchor = QComboBox()
        for a in Anchor:
            self.cmb_image_anchor.addItem(a.value, a)
        self.s_image_margin = self._ss(0, 50, int(self._cfg.image_margin * 100))
        self.row_image_custom = QWidget()
        ril = QHBoxLayout(self.row_image_custom)
        ril.setContentsMargins(0, 0, 0, 0)
        ril.setSpacing(6)
        self.s_image_cx = self._ss(0, 100, int(self._cfg.image_custom_x * 100), compact=True)
        self.s_image_cy = self._ss(0, 100, int(self._cfg.image_custom_y * 100), compact=True)
        ril.addWidget(QLabel("X"), 0)
        ril.addWidget(self.s_image_cx, 1)
        ril.addWidget(QLabel("Y"), 0)
        ril.addWidget(self.s_image_cy, 1)

        gf.addRow("文本位置", self.cmb_text_anchor)
        gf.addRow("文本边距(%)", self.s_text_margin)
        gf.addRow("文本自定义 X/Y(%)", self.row_text_custom)
        gf.addRow("图片位置", self.cmb_image_anchor)
        gf.addRow("图片边距(%)", self.s_image_margin)
        gf.addRow("图片自定义 X/Y(%)", self.row_image_custom)

        # ---- 组合设置 ----
        self.grp_combined, combined_card = self._section(root, "组合设置", expanded=False)
        cf = self._form(combined_card)

        self.cmb_layout = QComboBox()
        self.cmb_layout.addItem("左右布局（图片左+文字右）", "horizontal")
        self.cmb_layout.addItem("上下布局（图片上+文字下）", "vertical")
        self.cmb_layout.setCurrentIndex(0 if self._cfg.combined_layout == "horizontal" else 1)

        self.s_combined_gap = self._ss(0, 50, int(self._cfg.combined_gap * 1000), compact=True)
        self.s_combined_rotation = self._ss(-180, 180, int(self._cfg.combined_rotation), compact=True)
        row_comb = QWidget()
        cl = QHBoxLayout(row_comb)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        cl.addWidget(QLabel("间距"), 0)
        cl.addWidget(self.s_combined_gap, 1)
        cl.addWidget(QLabel("旋转°"), 0)
        cl.addWidget(self.s_combined_rotation, 1)

        cf.addRow("布局方向", self.cmb_layout)
        cf.addRow("间距/旋转", row_comb)

        # ---- 文本水印 ----
        self.sec_text, text_card = self._section(root, "文本水印", expanded=True)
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
        self.s_text_rotation = self._ss(-90, 90, int(self._cfg.text_rotation), compact=True)
        self.s_text_scale = self._ss(1, 50, int(self._cfg.text_scale * 100), compact=True)

        row_colors = QWidget()
        col = QHBoxLayout(row_colors)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        col.addWidget(QLabel("颜色"), 0)
        col.addWidget(self.btn_text_color, 0)
        col.addWidget(self.chk_text_stroke, 0)
        col.addStretch(1)
        col.addWidget(self.btn_stroke_color, 0)

        # 倾斜（组合模式下隐藏，由整体旋转统一控制）
        self.box_text_tilt = QWidget()
        tlt = QHBoxLayout(self.box_text_tilt)
        tlt.setContentsMargins(0, 0, 0, 0)
        tlt.setSpacing(6)
        tlt.addWidget(QLabel("倾斜°"), 0)
        tlt.addWidget(self.s_text_rotation, 1)
        # 大小
        self.box_text_size = QWidget()
        tsz = QHBoxLayout(self.box_text_size)
        tsz.setContentsMargins(0, 0, 0, 0)
        tsz.setSpacing(6)
        tsz.addWidget(QLabel("大小%"), 0)
        tsz.addWidget(self.s_text_scale, 1)
        row_rot = QWidget()
        rol = QHBoxLayout(row_rot)
        rol.setContentsMargins(0, 0, 0, 0)
        rol.setSpacing(10)
        rol.addWidget(self.box_text_tilt, 1)
        rol.addWidget(self.box_text_size, 1)

        tf.addRow(self.chk_text)
        tf.addRow("文本", self.edt_text)
        tf.addRow("", row_colors)
        tf.addRow("透明度(%)", self.s_text_opacity)
        tf.addRow("倾斜/大小", row_rot)

        # ---- 图片水印 ----
        self.sec_image, image_card = self._section(root, "图片水印", expanded=True)
        imf = self._form(image_card)

        self.chk_image = QCheckBox("启用图片水印")
        self.chk_image.setChecked(False)
        self.btn_load_image = QPushButton("导入…")
        self.cmb_image_shape = QComboBox()
        for label, key in IMAGE_SHAPES:
            self.cmb_image_shape.addItem(label, key)
        self.lbl_image_path = QLabel("未选择")
        self.lbl_image_path.setObjectName("PathLabel")
        self.lbl_image_path.setWordWrap(True)
        self.s_image_opacity = self._ss(0, 100, int(self._cfg.image_opacity * 100))
        self.s_image_rotation = self._ss(-90, 90, int(self._cfg.image_rotation), compact=True)
        self.s_image_scale = self._ss(1, 50, int(self._cfg.image_scale * 100), compact=True)

        row_load = QWidget()
        ll = QHBoxLayout(row_load)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)
        ll.addWidget(self.btn_load_image, 0)
        ll.addWidget(QLabel("形状"), 0)
        ll.addWidget(self.cmb_image_shape, 1)

        # 倾斜（组合模式下隐藏，由整体旋转统一控制）
        self.box_image_tilt = QWidget()
        ilt = QHBoxLayout(self.box_image_tilt)
        ilt.setContentsMargins(0, 0, 0, 0)
        ilt.setSpacing(6)
        ilt.addWidget(QLabel("倾斜°"), 0)
        ilt.addWidget(self.s_image_rotation, 1)
        self.box_image_size = QWidget()
        isz = QHBoxLayout(self.box_image_size)
        isz.setContentsMargins(0, 0, 0, 0)
        isz.setSpacing(6)
        isz.addWidget(QLabel("大小%"), 0)
        isz.addWidget(self.s_image_scale, 1)
        row_irot = QWidget()
        iol = QHBoxLayout(row_irot)
        iol.setContentsMargins(0, 0, 0, 0)
        iol.setSpacing(10)
        iol.addWidget(self.box_image_tilt, 1)
        iol.addWidget(self.box_image_size, 1)

        imf.addRow(self.chk_image)
        imf.addRow("图片", row_load)
        imf.addRow(self.lbl_image_path)
        imf.addRow("透明度(%)", self.s_image_opacity)
        imf.addRow("倾斜/大小", row_irot)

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
        self.cmb_image_shape.currentIndexChanged.connect(self._emit)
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
        self._update_scope_visibility()

    # ---- 按比例分组管理 ----
    @property
    def _cfg(self) -> WatermarkConfig:
        return self._configs[self._active_key]

    def _ensure_category(self, key: str):
        if key not in self._configs:
            base = self._configs[GLOBAL_KEY].clone()
            self._configs[key] = base

    def _update_scope_visibility(self):
        self.cmb_scope.setVisible(self._per_category)

    def _reset_active(self):
        """把当前活动配置恢复成默认值（旋转归零、位置复位），并同步到所有控件"""
        self._configs[self._active_key] = WatermarkConfig()
        self._load_active_to_controls()
        self._suspend = True
        try:
            self._update_visibility()
            self._update_custom_visibility()
        finally:
            self._suspend = False
        self._apply_to_cfg()
        self.configChanged.emit()

    def _rebuild_scope_combo(self):
        self.cmb_scope.blockSignals(True)
        self.cmb_scope.clear()
        self.cmb_scope.addItem("全局（所有图片）", GLOBAL_KEY)
        if self._per_category:
            for cat in ALL_CATEGORIES:
                self.cmb_scope.addItem(f"{cat.value}", cat.key)
        idx = self.cmb_scope.findData(self._active_key)
        if idx < 0:
            idx = 0
            self._active_key = GLOBAL_KEY
        self.cmb_scope.setCurrentIndex(idx)
        self.cmb_scope.blockSignals(False)

    def _on_per_category_toggled(self, on: bool):
        self._per_category = on
        if on:
            base = self._configs[GLOBAL_KEY].clone()
            for cat in ALL_CATEGORIES:
                if cat.key not in self._configs:
                    self._configs[cat.key] = base.clone()
        self._rebuild_scope_combo()
        self._update_scope_visibility()
        self.configChanged.emit()

    def _on_scope_changed(self, _idx: int):
        self._apply_to_cfg()
        new_key = self.cmb_scope.currentData()
        if not new_key:
            return
        self._ensure_category(new_key)
        self._active_key = new_key
        self._load_active_to_controls()
        self._suspend = True
        try:
            self._update_visibility()
            self._update_custom_visibility()
        finally:
            self._suspend = False
        self.configChanged.emit()

    def _load_active_to_controls(self):
        """把 _active_key 对应的配置同步到所有控件"""
        c = self._cfg
        self._suspend = True
        try:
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
            self._set_color_btn(self.btn_text_color, c.text_color)
            self._set_color_btn(self.btn_stroke_color, c.text_stroke_color)
            self.s_text_opacity.setValue(int(c.text_opacity * 100))
            self.s_text_rotation.setValue(int(c.text_rotation))
            self.s_text_scale.setValue(int(c.text_scale * 100))

            self.chk_image.setChecked(c.image_enabled)
            idx = self.cmb_image_shape.findData(getattr(c, "image_shape", "original"))
            if idx >= 0:
                self.cmb_image_shape.setCurrentIndex(idx)
            self.s_image_opacity.setValue(int(c.image_opacity * 100))
            self.s_image_rotation.setValue(int(c.image_rotation))
            self.s_image_scale.setValue(int(c.image_scale * 100))
            if c.image_path:
                self.lbl_image_path.setText(c.image_path)
                self._set_path_active(True)
            else:
                self.lbl_image_path.setText("未选择")
                self._set_path_active(False)
        finally:
            self._suspend = False

    # ---------- 构建工具 ----------
    def _section(self, parent_layout, title, expanded: bool = True):
        """可折叠分区：标题 + 白色卡片，返回 (CollapsibleSection, 卡片)"""
        sec = CollapsibleSection(title, expanded=expanded)
        parent_layout.addWidget(sec)
        return sec, sec.content

    def _form(self, card):
        form = QFormLayout(card)
        form.setContentsMargins(14, 6, 14, 6)
        form.setSpacing(8)
        form.setHorizontalSpacing(12)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        return form

    def _ss(self, lo, hi, val, compact: bool = False) -> SliderSpinBox:
        return SliderSpinBox(lo, hi, val, compact=compact)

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
        """根据组合模式显示/隐藏对应控件

        组合模式 = 图文合成一体编辑：位置/旋转统一控制，
        因此隐藏文本与图片各自的"倾斜"，只保留组合设置里的"整体旋转"。
        """
        combined = self.chk_combined.isChecked()
        self.grp_combined.setVisible(combined)
        # 组合模式自动展开"组合设置"，方便调整体旋转
        if hasattr(self, "grp_combined") and combined:
            self.grp_combined.set_expanded(True)

        self.cmb_anchor.setVisible(True)
        self.s_margin.setVisible(True)

        for w in (self.cmb_text_anchor, self.s_text_margin,
                  self.cmb_image_anchor, self.s_image_margin):
            self._set_form_row_visible(w, not combined)

        # 组合模式下隐藏各自倾斜（由整体旋转统一控制，避免内部错位/歪斜）
        self.box_text_tilt.setVisible(not combined)
        self.box_image_tilt.setVisible(not combined)
        self._update_custom_visibility()

    def _set_form_row_visible(self, field, visible: bool):
        """隐藏表单字段时同步隐藏它的标签，避免留下孤立的行标题"""
        field.setVisible(visible)
        form = getattr(self, "_geo_form", None)
        if form is not None:
            lbl = form.labelForField(field)
            if lbl is not None:
                lbl.setVisible(visible)

    def _update_custom_visibility(self):
        """自定义锚点被选中时显示对应的 X/Y 控件行"""
        combined = self.chk_combined.isChecked()
        is_custom = self.cmb_anchor.currentData() is Anchor.CUSTOM
        self._set_form_row_visible(self.row_custom, is_custom)

        show_text_custom = (not combined
                            and self.cmb_text_anchor.currentData() is Anchor.CUSTOM)
        self._set_form_row_visible(self.row_text_custom, show_text_custom)

        show_image_custom = (not combined
                             and self.cmb_image_anchor.currentData() is Anchor.CUSTOM)
        self._set_form_row_visible(self.row_image_custom, show_image_custom)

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
        c.image_shape = self.cmb_image_shape.currentData() or "original"
        c.image_opacity = self.s_image_opacity.value() / 100.0
        c.image_rotation = float(self.s_image_rotation.value())
        c.image_scale = self.s_image_scale.value() / 100.0

    # ---------- 公共 ----------
    def config(self) -> WatermarkConfig:
        """当前活动配置（用于单图预览）"""
        self._apply_to_cfg()
        return self._cfg.clone()

    def configs_for_export(self) -> Tuple[WatermarkConfig, dict]:
        """返回 (默认全局配置, {比例key: 配置})"""
        self._apply_to_cfg()
        default = self._configs[GLOBAL_KEY].clone()
        if not self._per_category:
            return default, {}
        by_cat = {}
        for cat in ALL_CATEGORIES:
            if cat.key in self._configs:
                by_cat[cat.key] = self._configs[cat.key].clone()
        return default, by_cat

    def active_category_key(self) -> str:
        return self._active_key

    def is_per_category(self) -> bool:
        return self._per_category

    def apply_config(self, cfg: WatermarkConfig):
        """把外部配置应用到全局配置并同步控件（用于恢复持久化/加载预设）"""
        self._configs[GLOBAL_KEY] = cfg.clone()
        self._active_key = GLOBAL_KEY
        self._per_category = False
        self.chk_per_category.blockSignals(True)
        self.chk_per_category.setChecked(False)
        self.chk_per_category.blockSignals(False)
        self._rebuild_scope_combo()
        self._update_scope_visibility()
        self._load_active_to_controls()
        self._update_visibility()
        self._update_custom_visibility()
        self._apply_to_cfg()
        self.configChanged.emit()

    @staticmethod
    def _select_anchor(combo: QComboBox, anchor: Anchor):
        idx = combo.findData(anchor)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    # ---- 持久化 ----
    def to_persist(self) -> dict:
        self._apply_to_cfg()
        return {
            "per_category": self._per_category,
            "active_key": self._active_key,
            "configs": {
                k: v.to_dict() for k, v in self._configs.items()
            },
        }

    def from_persist(self, data: dict):
        try:
            per = bool(data.get("per_category", False))
            saved = data.get("configs", {}) or {}
            self._configs = {}
            if GLOBAL_KEY in saved:
                self._configs[GLOBAL_KEY] = WatermarkConfig.from_dict(saved[GLOBAL_KEY])
            else:
                self._configs[GLOBAL_KEY] = WatermarkConfig()
            for cat in ALL_CATEGORIES:
                if cat.key in saved:
                    self._configs[cat.key] = WatermarkConfig.from_dict(saved[cat.key])
            self._active_key = data.get("active_key", GLOBAL_KEY)
            if self._active_key not in self._configs:
                self._active_key = GLOBAL_KEY
            self._per_category = per
            self._suspend = True
            try:
                self.chk_per_category.blockSignals(True)
                self.chk_per_category.setChecked(per)
                self.chk_per_category.blockSignals(False)
                self._rebuild_scope_combo()
                self._update_scope_visibility()
                self._load_active_to_controls()
                self._update_visibility()
                self._update_custom_visibility()
                self._apply_to_cfg()
            finally:
                self._suspend = False
            self.configChanged.emit()
        except Exception:
            self._configs = {GLOBAL_KEY: WatermarkConfig()}
            self._active_key = GLOBAL_KEY
            self._per_category = False
