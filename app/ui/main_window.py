# -*- coding: utf-8 -*-
"""主窗口：三栏布局 + 导入/导出/实时预览 + 缩放 + 预设"""
from __future__ import annotations

import json
import os
from typing import Optional

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QLabel, QFileDialog, QMessageBox, QStatusBar, QSizePolicy,
    QPushButton, QScrollArea, QFrame, QComboBox, QInputDialog,
)

from ..image_loader import ImageLoader, LoadedImage, SUPPORTED_IMPORT_EXTS, SUPPORTED_EXPORT_EXTS
from ..watermark import WatermarkConfig, WatermarkApplier
from ..workers import LoadWorker, ExportWorker
from .image_view import ImageView
from .info_panel import InfoPanel
from .watermark_panel import WatermarkPanel
from .export_dialog import ExportDialog
from .styles import DARK_QSS


ORG = "PixelSeal"
APP = "PixelSeal"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP)
        self.resize(1440, 880)
        self.setMinimumSize(960, 600)
        self.setAcceptDrops(True)

        self._loaded: Optional[LoadedImage] = None
        self._preview_base: Optional[Image.Image] = None
        self._preview_key = None          # 上次渲染预览所用的配置 key
        self._load_worker: Optional[LoadWorker] = None
        self._export_worker: Optional[ExportWorker] = None
        self._busy = False
        self._settings_ready = False

        self._build_toolbar()
        self._build_central()
        self._build_statusbar()

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(80)  # 减少防抖延迟
        self._preview_timer.timeout.connect(self._refresh_preview)

        self.watermark_panel.configChanged.connect(self._schedule_preview)

        self._set_no_image_state()
        self._restore_last_config()
        self._settings_ready = True  # 启动恢复完成后才在关闭时写回

    # ---------- 状态管理 ----------
    def _set_no_image_state(self):
        self.lbl_current.setText("未导入图片")
        self.lbl_status.setText("就绪")
        self.info_panel.clear_info()
        self.view_original.set_image(None)
        self.view_preview.set_image(None)
        self.act_export.setEnabled(False)
        self._update_zoom_labels()

    def _set_loaded_state(self, loaded: LoadedImage):
        self._loaded = loaded
        w, h = loaded.image.size
        name = os.path.basename(loaded.source_path)
        self.lbl_current.setText(f"{name} · {w}×{h} · {loaded.source_ext.upper()}")
        self.act_export.setEnabled(True)

    def _set_busy(self, busy: bool, text: str = ""):
        self._busy = busy
        self.act_open.setEnabled(not busy)
        self.act_export.setEnabled(not busy and self._loaded is not None)
        for act in (self.act_save_preset, self.act_del_preset):
            act.setEnabled(not busy)
        self.preset_combo.setEnabled(not busy)
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor) if busy else QCursor(Qt.ArrowCursor))
        if text:
            self.lbl_status.setText(text)

    # ---------- UI 构建 ----------
    def _build_toolbar(self):
        tb = self.addToolBar("主工具栏")
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)

        self.lbl_title = QLabel(APP)
        self.lbl_title.setObjectName("AppTitle")
        tb.addWidget(self.lbl_title)

        tb.addSeparator()

        self.lbl_current = QLabel("未导入图片")
        self.lbl_current.setObjectName("ToolbarFile")
        tb.addWidget(self.lbl_current)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)

        self.act_open = QAction("导入图片", self)
        self.act_open.setShortcut("Ctrl+O")
        self.act_open.setStatusTip("导入图片文件 (JPG/PNG/RAW/HEIC 等)，也可直接拖入窗口")
        self.act_open.triggered.connect(self.open_image)
        tb.addAction(self.act_open)
        tb.widgetForAction(self.act_open).setObjectName("SecondaryButton")

        self.act_export = QAction("导出图片", self)
        self.act_export.setShortcut("Ctrl+E")
        self.act_export.setStatusTip("导出加水印后的图片，可选择格式/质量与 EXIF 隐私选项")
        self.act_export.triggered.connect(self.export_image)
        self.act_export.setEnabled(False)
        tb.addAction(self.act_export)
        tb.widgetForAction(self.act_export).setObjectName("PrimaryButton")

        tb.addSeparator()

        lbl_preset = QLabel(" 预设: ")
        tb.addWidget(lbl_preset)

        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(140)
        tb.addWidget(self.preset_combo)

        self.act_save_preset = QAction("保存预设", self)
        self.act_save_preset.triggered.connect(self._save_preset)
        tb.addAction(self.act_save_preset)
        tb.widgetForAction(self.act_save_preset).setObjectName("SecondaryButton")

        self.act_del_preset = QAction("删除预设", self)
        self.act_del_preset.triggered.connect(self._delete_preset)
        tb.addAction(self.act_del_preset)
        tb.widgetForAction(self.act_del_preset).setObjectName("SecondaryButton")

        self._reload_presets(select_first=False)
        self.preset_combo.currentIndexChanged.connect(self.on_preset_selected)

    def _make_section(self, title):
        """iOS 风格分区：小标题 + 白色卡片，返回 (外层容器, 卡片)"""
        holder = QWidget()
        v = QVBoxLayout(holder)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        hdr = QLabel(title)
        hdr.setObjectName("SectionHeader")
        card = QFrame()
        card.setObjectName("Card")
        v.addWidget(hdr)
        v.addWidget(card, 1)
        return holder, card

    def _build_central(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)

        main_split = QSplitter(Qt.Horizontal)
        main_split.setHandleWidth(6)

        # 左：原图 + 缩放控件
        left_holder, left_card = self._make_section("原图")
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(8, 8, 8, 8)
        ll.setSpacing(6)
        self.view_original = ImageView("原图")
        ll.addWidget(self.view_original, 1)
        self._add_zoom_bar(ll, "view_original")
        main_split.addWidget(left_holder)

        # 中：预览 + 缩放控件
        mid_holder, mid_card = self._make_section("加水印后实时预览")
        ml = QVBoxLayout(mid_card)
        ml.setContentsMargins(8, 8, 8, 8)
        ml.setSpacing(6)
        self.view_preview = ImageView("预览")
        ml.addWidget(self.view_preview, 1)
        self._add_zoom_bar(ml, "view_preview")
        main_split.addWidget(mid_holder)

        # 右：信息 + 水印调整 —— 整体滚动
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        right_content = QWidget()
        rc = QVBoxLayout(right_content)
        rc.setContentsMargins(0, 0, 4, 0)
        rc.setSpacing(6)

        self.info_panel = InfoPanel()
        self.watermark_panel = WatermarkPanel()

        rc.addWidget(self.watermark_panel)
        rc.addWidget(self.info_panel)
        rc.addStretch(1)

        right_scroll.setWidget(right_content)

        main_split.addWidget(right_scroll)
        main_split.setSizes([520, 520, 360])
        main_split.setChildrenCollapsible(False)
        main_split.setStretchFactor(0, 1)
        main_split.setStretchFactor(1, 1)
        main_split.setStretchFactor(2, 0)

        root.addWidget(main_split)
        self.setCentralWidget(central)

    def _add_zoom_bar(self, layout: QVBoxLayout, attr_prefix: str):
        """为图像视图添加缩放控制条"""
        bar = QWidget()
        bar.setObjectName("ZoomBar")
        bar.setFixedHeight(32)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(4, 4, 4, 4)
        bl.setSpacing(4)

        btn_fit = QPushButton("适应")
        btn_fit.setFixedSize(48, 24)
        btn_actual = QPushButton("1:1")
        btn_actual.setFixedSize(38, 24)
        btn_minus = QPushButton("−")
        btn_minus.setFixedSize(26, 24)
        btn_plus = QPushButton("+")
        btn_plus.setFixedSize(26, 24)

        lbl_zoom = QLabel("100%")
        lbl_zoom.setObjectName("ZoomLabel")
        lbl_zoom.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        bl.addWidget(btn_fit)
        bl.addWidget(btn_minus)
        bl.addWidget(btn_plus)
        bl.addWidget(btn_actual)
        bl.addStretch(1)
        bl.addWidget(lbl_zoom)

        view = getattr(self, attr_prefix)
        btn_fit.clicked.connect(view._fit_to_window)
        btn_actual.clicked.connect(view._actual_size)
        btn_minus.clicked.connect(lambda: view.zoom_by(1 / 1.2))
        btn_plus.clicked.connect(lambda: view.zoom_by(1.2))

        if attr_prefix == "view_original":
            self._orig_zoom_label = lbl_zoom
        else:
            self._prev_zoom_label = lbl_zoom

        # 缩放变化时更新标签（由视图自身的 zoomChanged 信号驱动）
        view.zoomChanged.connect(self._update_zoom_labels)

        layout.addWidget(bar)

    def _update_zoom_labels(self):
        if hasattr(self, '_orig_zoom_label'):
            z = self.view_original.current_zoom()
            self._orig_zoom_label.setText(f"{int(z * 100)}%")
        if hasattr(self, '_prev_zoom_label'):
            z = self.view_preview.current_zoom()
            self._prev_zoom_label.setText(f"{int(z * 100)}%")

    def _build_statusbar(self):
        sb = QStatusBar()
        self.lbl_status = QLabel("就绪")
        sb.addWidget(self.lbl_status)
        self.setStatusBar(sb)

    # ---------- 拖拽导入 ----------
    def dragEnterEvent(self, event):
        if self._busy:
            return
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and ImageLoader.is_supported(path):
                event.acceptProposedAction()
                return

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and ImageLoader.is_supported(path):
                self._load_path(path)
                return

    # ---------- 导入 ----------
    def open_image(self):
        filters = "图片 (%s);;全部 (*.*)" % " ".join(f"*.{e}" for e in SUPPORTED_IMPORT_EXTS)
        path, _ = QFileDialog.getOpenFileName(self, "选择图片", "", filters)
        if not path:
            return
        self._load_path(path)

    def _load_path(self, path: str):
        if self._busy:
            return
        self._set_busy(True, "加载中…")
        self._load_worker = LoadWorker(path, self)
        self._load_worker.ready.connect(self._on_load_ready)
        self._load_worker.failed.connect(self._on_load_failed)
        self._load_worker.start()

    def _on_load_ready(self, loaded, info, preview_base):
        self._set_busy(False)
        self._set_loaded_state(loaded)
        self._preview_base = preview_base
        self._preview_key = None  # 换图后缓存失效

        try:
            self.view_original.set_image(loaded.image)
        except Exception as e:
            self.view_original.set_image(None)

        if info is not None:
            self.info_panel.show_info(info)
        else:
            self.info_panel.show_info(None)

        self._refresh_preview()
        self.lbl_status.setText("已加载")

    def _on_load_failed(self, msg: str):
        self._set_busy(False)
        QMessageBox.critical(self, "加载失败", f"无法加载图片:\n{msg}")
        self.lbl_status.setText("加载失败")

    # ---------- 预览 ----------
    def _schedule_preview(self):
        if self._loaded is None:
            return
        self._preview_timer.start()

    @staticmethod
    def _cfg_key(cfg: WatermarkConfig):
        return tuple(sorted(cfg.to_dict().items()))

    def _refresh_preview(self):
        if self._loaded is None:
            return
        if self._preview_base is None:
            self.view_preview.set_image(self._loaded.image)
            self.lbl_status.setText("预览不可用")
            self._update_zoom_labels()
            return

        cfg = self.watermark_panel.config()
        key = self._cfg_key(cfg)
        if key == self._preview_key:
            return  # 配置未变，直接复用上次渲染结果

        try:
            preview = WatermarkApplier.apply(self._preview_base, cfg)
            self._preview_key = key
            self.view_preview.set_image(preview, keep_view=True)
            self.lbl_status.setText("预览已更新")
        except Exception as e:
            self.view_preview.set_image(self._preview_base)
            self.lbl_status.setText(f"水印渲染失败: {e}")
        self._update_zoom_labels()

    # ---------- 导出 ----------
    def export_image(self):
        if self._loaded is None:
            QMessageBox.information(self, "导出", "请先导入图片。")
            return
        if self._busy:
            return

        base, _ = os.path.splitext(self._loaded.source_path)
        ext = self._loaded.source_ext if self._loaded.source_ext in SUPPORTED_EXPORT_EXTS else "png"

        dlg = ExportDialog(default_ext=ext, parent=self)
        if dlg.exec() != ExportDialog.Accepted:
            return
        opts = dlg.values()

        default = f"{base}_watermarked.{opts['ext']}"
        filters = ";;".join(f"{e.upper()} (*.{e})" for e in SUPPORTED_EXPORT_EXTS) + ";;全部 (*.*)"
        path, _ = QFileDialog.getSaveFileName(self, "导出图片", default, filters)
        if not path:
            return
        # 确保扩展名与所选格式一致
        root, cur = os.path.splitext(path)
        cur_ext = cur.lstrip(".").lower()
        if cur_ext != opts["ext"]:
            path = f"{root}.{opts['ext']}"

        cfg = self.watermark_panel.config()
        self._set_busy(True, "渲染全分辨率并导出…")
        self._export_worker = ExportWorker(
            self._loaded.image, cfg, path,
            fmt=opts["ext"], quality=opts["quality"],
            exif_mode=opts["exif_mode"], max_side=opts["max_side"],
            parent=self,
        )
        self._export_worker.done.connect(self._on_export_done)
        self._export_worker.failed.connect(self._on_export_failed)
        self._export_worker.start()

    def _on_export_done(self, path: str):
        self._set_busy(False)
        self.lbl_status.setText(f"已导出: {os.path.basename(path)}")

    def _on_export_failed(self, msg: str):
        self._set_busy(False)
        QMessageBox.critical(self, "导出失败", f"导出失败:\n{msg}")
        self.lbl_status.setText("导出失败")

    # ---------- 持久化与预设 ----------
    def _settings(self):
        from PySide6.QtCore import QSettings
        return QSettings(ORG, APP)

    def _restore_last_config(self):
        raw = self._settings().value("last_config", "")
        if not raw:
            return
        try:
            cfg = WatermarkConfig.from_dict(json.loads(raw))
            self.watermark_panel.apply_config(cfg)
        except Exception:
            pass

    def closeEvent(self, event):
        if self._settings_ready:
            try:
                cfg = self.watermark_panel.config()
                self._settings().setValue("last_config", json.dumps(cfg.to_dict()))
            except Exception:
                pass
        super().closeEvent(event)

    def _reload_presets(self, select_first: bool = True):
        combo = self.preset_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("选择预设…", None)
        presets = self._read_presets()
        for name in sorted(presets):
            combo.addItem(name, name)
        combo.blockSignals(False)
        if select_first and combo.count() > 1:
            combo.setCurrentIndex(1)

    def _read_presets(self) -> dict:
        raw = self._settings().value("presets", "")
        try:
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def _write_presets(self, presets: dict):
        self._settings().setValue("presets", json.dumps(presets, ensure_ascii=False))

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "保存预设", "预设名称:")
        if not ok or not name.strip():
            return
        name = name.strip()
        presets = self._read_presets()
        presets[name] = self.watermark_panel.config().to_dict()
        self._write_presets(presets)
        self._reload_presets()
        self.preset_combo.setCurrentIndex(self.preset_combo.findData(name))
        self.lbl_status.setText(f"预设已保存: {name}")

    def _delete_preset(self):
        name = self.preset_combo.currentData()
        if not name:
            QMessageBox.information(self, "删除预设", "请先在下拉框中选择要删除的预设。")
            return
        presets = self._read_presets()
        presets.pop(name, None)
        self._write_presets(presets)
        self._reload_presets()
        self.lbl_status.setText(f"预设已删除: {name}")

    def on_preset_selected(self, index: int):
        name = self.preset_combo.itemData(index)
        if not name:
            return
        presets = self._read_presets()
        if name in presets:
            try:
                cfg = WatermarkConfig.from_dict(presets[name])
                self.watermark_panel.apply_config(cfg)
                self.lbl_status.setText(f"已加载预设: {name}")
            except Exception as e:
                QMessageBox.warning(self, "加载预设失败", str(e))
