# -*- coding: utf-8 -*-
"""iOS 浅色（极简白）主题样式表 (QSS)

设计语言参考 iOS 浅色模式「分组列表」风格：
- 分组底色 #F2F2F7，卡片 #FFFFFF
- 系统蓝 #007AFF，开关绿 #34C759
- 分区标题 + 白色圆角卡片、细分割线、克制灰阶
"""

IOS_LIGHT_QSS = """
* {
    font-family: "SF Pro Display", "PingFang SC", "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #1C1C1E;
    outline: none;
}

QMainWindow {
    background-color: #F2F2F7;
}

/* ---------- 顶部导航栏 ---------- */
QToolBar {
    background-color: #FFFFFF;
    border: none;
    border-bottom: 1px solid #E5E5EA;
    padding: 9px 16px;
    spacing: 8px;
}
QToolBar::separator {
    background: #E5E5EA;
    width: 1px;
    height: 18px;
    margin: 0 6px;
}

QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1C1C1E;
}
QLabel#ToolbarFile {
    color: #8E8E93;
    font-size: 12px;
}

/* 次要按钮：浅灰底蓝字 */
QToolButton#SecondaryButton {
    background-color: #F2F2F7;
    color: #007AFF;
    border: none;
    border-radius: 8px;
    padding: 6px 16px;
    font-weight: 600;
}
QToolButton#SecondaryButton:hover { background-color: #E9E9EB; }
QToolButton#SecondaryButton:pressed { background-color: #D9D9DE; }
QToolButton#SecondaryButton:disabled { color: #C7C7CC; background-color: #F2F2F7; }

/* 主按钮：蓝底白字 */
QToolButton#PrimaryButton {
    background-color: #007AFF;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 6px 18px;
    font-weight: 600;
}
QToolButton#PrimaryButton:hover { background-color: #3395FF; }
QToolButton#PrimaryButton:pressed { background-color: #0062CC; }
QToolButton#PrimaryButton:disabled { background-color: #C7C7CC; color: #FFFFFF; }

QStatusBar {
    background-color: #FFFFFF;
    color: #8E8E93;
    border-top: 1px solid #E5E5EA;
}
QStatusBar QLabel { color: #8E8E93; }

/* ---------- 分区标题与卡片 ---------- */
QLabel#PanelTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1C1C1E;
    padding: 4px 4px 2px 4px;
}
QLabel#SectionHeader {
    color: #8E8E93;
    font-size: 12px;
    font-weight: 600;
    padding: 8px 4px 4px 4px;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: none;
    border-radius: 12px;
}

QLabel#PlaceholderLabel {
    color: #C7C7CC;
    font-size: 14px;
    padding: 30px;
}
QLabel#PathLabel {
    color: #C7C7CC;
    font-size: 12px;
}
QLabel#PathLabel[active="true"] {
    color: #007AFF;
}

/* ---------- 普通按钮 ---------- */
QPushButton {
    background-color: #F2F2F7;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
    color: #1C1C1E;
}
QPushButton:hover { background-color: #E9E9EB; }
QPushButton:pressed { background-color: #D9D9DE; }
QPushButton:disabled { background-color: #F2F2F7; color: #C7C7CC; }

/* 颜色样本按钮 */
QPushButton#ColorSwatch {
    border: 1px solid #E5E5EA;
    border-radius: 7px;
    padding: 0;
}
QPushButton#ColorSwatch:hover { border: 1px solid #C7C7CC; }

/* ---------- 缩放控制条 ---------- */
QWidget#ZoomBar {
    background: transparent;
}
QWidget#ZoomBar QPushButton {
    background-color: #F2F2F7;
    border: none;
    border-radius: 6px;
    font-size: 12px;
    color: #1C1C1E;
}
QWidget#ZoomBar QPushButton:hover { background-color: #E9E9EB; }
QWidget#ZoomBar QPushButton:pressed { background-color: #D9D9DE; }
QLabel#ZoomLabel {
    color: #8E8E93;
    font-size: 11px;
    min-width: 46px;
}

/* ---------- 输入控件 ---------- */
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    background-color: #F2F2F7;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 10px;
    color: #1C1C1E;
    selection-background-color: #007AFF;
    selection-color: #FFFFFF;
}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QLineEdit:hover {
    background-color: #E9E9EB;
}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {
    border: 1px solid #007AFF;
    background-color: #FFFFFF;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #8E8E93;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #E5E5EA;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #E9E9EB;
    selection-color: #1C1C1E;
    outline: 0;
}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 14px;
    border: none;
    background: transparent;
}

/* ---------- 可折叠分区标题 ---------- */
QToolButton#SectionHeaderBtn {
    background: transparent;
    border: none;
    color: #8E8E93;
    font-size: 12px;
    font-weight: 600;
    text-align: left;
    padding: 8px 4px 4px 4px;
    border-radius: 6px;
}
QToolButton#SectionHeaderBtn:hover { color: #007AFF; }

/* ---------- iOS 开关样式复选框 ---------- */
QCheckBox {
    spacing: 8px;
    color: #1C1C1E;
}
QCheckBox::indicator {
    width: 42px;
    height: 25px;
    border-radius: 13px;
    background-color: #E9E9EB;
    border: none;
}
QCheckBox::indicator:hover { background-color: #D9D9DE; }
QCheckBox::indicator:checked { background-color: #34C759; }

/* ---------- 滑块 ---------- */
QSlider::groove:horizontal {
    height: 4px;
    background-color: #E9E9EB;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background-color: #007AFF;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background-color: #FFFFFF;
    border: 1px solid #D9D9DE;
    width: 22px;
    height: 22px;
    margin: -9px 0;
    border-radius: 11px;
}
QSlider::handle:horizontal:hover { border: 1px solid #C7C7CC; }
QSlider::handle:horizontal:pressed { border: 1px solid #007AFF; }

/* ---------- 信息面板 ---------- */
QTreeWidget {
    background-color: #FFFFFF;
    border: none;
    alternate-background-color: #FFFFFF;
}
QTreeWidget::item {
    padding: 5px 2px;
    border-bottom: 1px solid #F2F2F7;
}
QTreeWidget::item:hover, QTreeWidget::item:selected {
    background-color: transparent;
}
QHeaderView::section {
    background-color: #FFFFFF;
    color: #8E8E93;
    border: none;
    border-bottom: 1px solid #E5E5EA;
    padding: 4px 2px;
    font-size: 11px;
    font-weight: 600;
}

/* ---------- 滚动条 ---------- */
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget#qt_scrollarea_viewport { background: transparent; border: none; }
QScrollArea > QWidget#qt_scrollarea_viewport > QWidget { background: transparent; }
QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    border: none;
}
QScrollBar::handle:vertical {
    background-color: #D9D9DE;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background-color: #C7C7CC; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal {
    background-color: transparent;
    height: 8px;
    border: none;
}
QScrollBar::handle:horizontal {
    background-color: #D9D9DE;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover { background-color: #C7C7CC; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }

/* ---------- 图像视图 ---------- */
QGraphicsView {
    background-color: #F2F2F7;
    border: none;
    border-radius: 10px;
}

/* ---------- 分割器 ---------- */
QSplitter::handle { background-color: #F2F2F7; }
QSplitter::handle:hover { background-color: #C7C7CC; }
QSplitter::handle:horizontal { width: 6px; }
QSplitter::handle:vertical { height: 6px; }

/* ---------- 菜单 ---------- */
QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E5E5EA;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 20px;
    border-radius: 6px;
    color: #1C1C1E;
}
QMenu::item:selected {
    background-color: #E9E9EB;
    color: #1C1C1E;
}

QToolTip {
    background-color: #1C1C1E;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
}

/* ---------- 对话框 / 列表 / 下拉弹层（避免跟随系统深色变成黑底） ---------- */
QDialog, QMessageBox {
    background-color: #F2F2F7;
}
QListWidget, QListView, QTreeView {
    background-color: #F2F2F7;
    border: none;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1C1C1E;
    border: 1px solid #E5E5EA;
    selection-background-color: #E9E9EB;
    selection-color: #1C1C1E;
    outline: none;
}
QProgressBar {
    background-color: #E9E9EB;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #007AFF;
    border-radius: 4px;
}
"""

# 兼容旧引用
DARK_QSS = IOS_LIGHT_QSS


def apply_light_palette(app):
    """固定浅色调色板：系统开启深色模式时，未被 QSS 覆盖的原生部件也不会变黑"""
    from PySide6.QtGui import QPalette, QColor

    pal = app.palette()
    pal.setColor(QPalette.Window, QColor("#F2F2F7"))
    pal.setColor(QPalette.WindowText, QColor("#1C1C1E"))
    pal.setColor(QPalette.Base, QColor("#FFFFFF"))
    pal.setColor(QPalette.AlternateBase, QColor("#F2F2F7"))
    pal.setColor(QPalette.Text, QColor("#1C1C1E"))
    pal.setColor(QPalette.Button, QColor("#FFFFFF"))
    pal.setColor(QPalette.ButtonText, QColor("#1C1C1E"))
    pal.setColor(QPalette.Highlight, QColor("#007AFF"))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ToolTipBase, QColor("#1C1C1E"))
    pal.setColor(QPalette.ToolTipText, QColor("#FFFFFF"))
    pal.setColor(QPalette.PlaceholderText, QColor("#8E8E93"))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor("#C7C7CC"))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#C7C7CC"))
    app.setPalette(pal)
