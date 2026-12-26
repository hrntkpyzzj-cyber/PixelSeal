# -*- coding: utf-8 -*-
"""主窗口：批量加水印

布局：左侧批量列表 + 中间原图/预览对比 + 右侧水印配置
能力：批量导入、按画面比例分组配置、每张可预览、批量导出
"""
from __future__ import annotations

import json
import os
from typing import Optional, List

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QLabel, QFileDialog, QMessageBox, QStatusBar, QSizePolicy,
    QPushButton, QScrollArea, QFrame, QComboBox, QInputDialog, QProgressBar,
)

from ..image_loader import ImageLoader, LoadedImage, SUPPORTED_IMPORT_EXTS, SUPPORTED_EXPORT_EXTS
from ..watermark import WatermarkConfig, WatermarkApplier
from ..workers import LoadWorker  # 单图加载仍保留用于首次加载兜底
from ..batch_worker import (
    BatchItem, BatchLoadWorker, BatchExportWorker,
)
from .image_view import ImageView
from .info_panel import InfoPanel
from .watermark_panel import WatermarkPanel, CollapsibleSection
from .batch_list_view import BatchListWidget
from .batch_export_dialog import BatchExportDialog
from .styles import IOS_LIGHT_QSS


ORG = "PixelSeal"
APP = "PixelSeal"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP + " · 批量加水印")
        self.resize(1480, 900)
        self.setMinimumSize(1080, 660)
        self.setAcceptDrops(True)

        # 批量状态
        self._items: List[BatchItem] = []
        self._current: Optional[BatchItem] = None
        self._preview_key = None          # 上次渲染预览所用的配置 key
        self._load_worker: Optional[BatchLoadWorker] = None
        self._export_worker: Optional[BatchExportWorker] = None
        self._busy = False
        self._settings_ready = False

        self._build_toolbar()
        self._build_central()
        self._build_statusbar()

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(80)
        self._preview_timer.timeout.connect(self._refresh_preview)

        self.watermark_panel.configChanged.connect(self._schedule_preview)
        self.batch_list.currentChanged.connect(self._on_current_changed)
        self.batch_list.itemsChanged.connect(self._on_items_changed)

        self._set_empty_state()
        self._restore_last_config()
        self._settings_ready = True

    # ---------- 状态管理 ----------
    def _set_empty_state(self):
        self.lbl_current.setText("未导入图片")
        self.lbl_status.setText("就绪")
        self.info_panel.clear_info()
        self.view_original.set_image(None)
        self.view_preview.set_image(None)
        self.act_export.setEnabled(False)
        self._update_zoom_labels()

    def _set_busy(self, busy: bool, text: str = ""):
        self._busy = busy
        self.act_open.setEnabled(not busy)
        self.act_export.setEnabled(not busy and bool(self._items))
        for act in (self.act_save_preset, self.act_del_preset, self.act_clear):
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

        self.act_open = QAction("批量导入", self)
        self.act_open.setShortcut("Ctrl+O")
        self.act_open.setStatusTip("选择多张图片批量导入，也可直接拖入窗口")
        self.act_open.triggered.connect(self.open_images)
        tb.addAction(self.act_open)
        tb.widgetForAction(self.act_open).setObjectName("SecondaryButton")

        self.act_clear = QAction("清空", self)
        self.act_clear.setStatusTip("清空批量列表")
        self.act_clear.triggered.connect(self._clear_all)
        tb.addAction(self.act_clear)
        tb.widgetForAction(self.act_clear).setObjectName("SecondaryButton")

        self.act_export = QAction("批量导出", self)
        self.act_export.setShortcut("Ctrl+E")
        self.act_export.setStatusTip("为所有图片渲染水印并批量导出")
        self.act_export.triggered.connect(self.export_batch)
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

        # 进度条
        self._progress = QProgressBar()
        self._progress.setFixedWidth(160)
        self._progress.setVisible(False)
        self._progress.setTextVisible(True)
        tb.addWidget(self._progress)

    def _make_section(self, title):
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
        root.setContentsMargins(10, 10, 10, 10)

        main_split = QSplitter(Qt.Horizontal)
        main_split.setHandleWidth(6)

        # 左：批量列表
        left_holder = QWidget()
        ll = QVBoxLayout(left_holder)
        ll.setContentsMargins(0, 0, 0, 0)
        self.batch_list = BatchListWidget()
        ll.addWidget(self.batch_list)
        main_split.addWidget(left_holder)

        # 中左：原图
        ol_holder, ol_card = self._make_section("原图")
        ol = QVBoxLayout(ol_card)
        ol.setContentsMargins(8, 8, 8, 8)
        ol.setSpacing(6)
        self.view_original = ImageView("原图")
        ol.addWidget(self.view_original, 1)
        self._add_zoom_bar(ol, "view_original")
        main_split.addWidget(ol_holder)

        # 中右：预览
        pr_holder, pr_card = self._make_section("加水印后实时预览")
        pr = QVBoxLayout(pr_card)
        pr.setContentsMargins(8, 8, 8, 8)
        pr.setSpacing(6)
        self.view_preview = ImageView("预览")
        pr.addWidget(self.view_preview, 1)
        self._add_zoom_bar(pr, "view_preview")
        main_split.addWidget(pr_holder)

        # 右：水印调整 + 信息（滚动）
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        right_content = QWidget()
        rc = QVBoxLayout(right_content)
        rc.setContentsMargins(0, 0, 4, 0)
        rc.setSpacing(6)

        self.watermark_panel = WatermarkPanel()
        self.info_panel = InfoPanel()
        self.info_panel.hide_title()

        # 图片信息收进可折叠分区，默认收起，精简编辑界面
        self.sec_info = CollapsibleSection("图片信息（点击展开）", expanded=False)
        il = QVBoxLayout(self.sec_info.content)
        il.setContentsMargins(8, 8, 8, 8)
        il.addWidget(self.info_panel)

        rc.addWidget(self.watermark_panel)
        rc.addWidget(self.sec_info)
        rc.addStretch(1)

        right_scroll.setWidget(right_content)
        main_split.addWidget(right_scroll)

        main_split.setSizes([240, 380, 380, 400])
        main_split.setChildrenCollapsible(False)
        main_split.setStretchFactor(0, 0)
        main_split.setStretchFactor(1, 1)
        main_split.setStretchFactor(2, 1)
        main_split.setStretchFactor(3, 0)
        # 各栏最小宽度：右侧编辑区必须容纳表单控件，否则边缘文字/数字会被裁掉
        left_holder.setMinimumWidth(190)
        ol_holder.setMinimumWidth(200)
        pr_holder.setMinimumWidth(200)
        right_scroll.setMinimumWidth(390)

        root.addWidget(main_split)
        self.setCentralWidget(central)

    def _add_zoom_bar(self, layout: QVBoxLayout, attr_prefix: str):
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
        paths = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and ImageLoader.is_supported(path):
                paths.append(path)
        if paths:
            self._load_paths(paths)

    # ---------- 批量导入 ----------
    def open_images(self):
        filters = "图片 (%s);;全部 (*.*)" % " ".join(f"*.{e}" for e in SUPPORTED_IMPORT_EXTS)
        start_dir = self._settings().value("last_import_dir", "")
        paths, _ = QFileDialog.getOpenFileNames(self, "选择图片（可多选）", start_dir, filters)
        if not paths:
            return
        self._settings().setValue("last_import_dir", os.path.dirname(paths[0]))
        self._load_paths(paths)

    def _load_paths(self, paths: List[str]):
        if self._busy:
            return
        self._set_busy(True, f"正在加载 {len(paths)} 张图片…")
        self._progress.setVisible(True)
        self._progress.setRange(0, len(paths))
        self._progress.setValue(0)
        self._progress.setFormat("加载中 %v/%m")
        # 清空旧预览缓存
        self._preview_key = None
        self._load_worker = BatchLoadWorker(paths, self)
        self._load_worker.progress.connect(self._on_load_progress)
        self._load_worker.finished_all.connect(self._on_load_finished)
        self._load_worker.start()

    def _on_load_progress(self, item: BatchItem):
        # 增量追加到批量列表（append_items 内部会刷新计数与选中）
        self.batch_list.append_items([item])
        self._progress.setValue(self._progress.value() + 1)

    def _on_load_finished(self, items):
        self._set_busy(False)
        self._progress.setVisible(False)
        self.act_export.setEnabled(bool(self._items))
        if not self._items:
            self.lbl_status.setText("未加载任何图片")
            return
        # 选中第一张
        self.batch_list._list.setCurrentRow(0)
        n_ok = sum(1 for it in self._items if it.ok)
        n_fail = len(self._items) - n_ok
        if n_fail:
            self.lbl_status.setText(f"已加载 {n_ok} 张（{n_fail} 张失败）")
        else:
            self.lbl_status.setText(f"已加载 {n_ok} 张")
        self.lbl_current.setText(f"批量：{n_ok} 张")

    def _on_load_failed(self, path, msg):
        # 由 finished 统计，这里不弹窗避免刷屏
        pass

    # ---------- 当前选中变化 ----------
    def _on_current_changed(self, item: Optional[BatchItem]):
        self._current = item
        self._preview_key = None  # 切换图片后预览缓存失效
        if item is None:
            self.view_original.set_image(None)
            self.view_preview.set_image(None)
            self.info_panel.clear_info()
            self.lbl_current.setText("未选择图片")
            self.act_export.setEnabled(bool(self._items))
            self._update_zoom_labels()
            return

        name = item.filename
        if item.ok and item.loaded is not None:
            w, h = item.loaded.original_size or item.loaded.image.size
            cat = item.aspect.category.value if item.aspect else "—"
            self.lbl_current.setText(f"{name} · {w}×{h} · {cat}")
            try:
                self.view_original.set_image(item.loaded.image)
            except Exception:
                self.view_original.set_image(None)
            # 信息面板
            try:
                from ..metadata import MetadataReader
                info = MetadataReader.read(item.loaded)
                self.info_panel.show_info(info)
            except Exception:
                self.info_panel.show_info(None)
        else:
            self.view_original.set_image(None)
            self.view_preview.set_image(None)
            self.info_panel.clear_info()
            self.lbl_current.setText(f"{name} · 加载失败：{item.error}")

        self._refresh_preview()

    def _on_items_changed(self):
        self._items = self.batch_list.all_items()
        self.act_export.setEnabled(bool(self._items))
        if not self._items:
            self._set_empty_state()
        else:
            n = len(self._items)
            self.lbl_current.setText(f"批量：{n} 张")

    def _clear_all(self):
        if self._busy:
            return
        if not self._items:
            return
        r = QMessageBox.question(self, "清空列表",
                                 f"确定清空批量列表中的 {len(self._items)} 张图片吗？\n（不会删除原文件）")
        if r != QMessageBox.Yes:
            return
        self.batch_list.clear()
        self._current = None
        self._preview_key = None

    # ---------- 预览 ----------
    def _schedule_preview(self):
        if self._current is None:
            return
        self._preview_timer.start()

    @staticmethod
    def _cfg_key(cfg: WatermarkConfig):
        return tuple(sorted(cfg.to_dict().items()))

    def _refresh_preview(self):
        if self._current is None or not self._current.ok:
            return
        base = self._current.preview_base
        if base is None:
            # 用原图兜底
            try:
                from ..workers import make_preview_base
                base = make_preview_base(self._current.loaded.image)
                self._current.preview_base = base
            except Exception:
                self.view_preview.set_image(self._current.loaded.image)
                self.lbl_status.setText("预览不可用")
                self._update_zoom_labels()
                return

        cfg = self.watermark_panel.config()
        key = self._cfg_key(cfg)
        # 同时纳入图片本身，避免不同图共用缓存
        cache_key = (id(self._current), key)
        if cache_key == self._preview_key:
            return
        try:
            preview = WatermarkApplier.apply(base, cfg)
            self._preview_key = cache_key
            self.view_preview.set_image(preview, keep_view=True)
            self.lbl_status.setText("预览已更新")
        except Exception as e:
            self.view_preview.set_image(base)
            self.lbl_status.setText(f"水印渲染失败: {e}")
        self._update_zoom_labels()

    # ---------- 批量导出 ----------
    def export_batch(self):
        if not self._items:
            QMessageBox.information(self, "批量导出", "请先导入图片。")
            return
        if self._busy:
            return
        ok_items = [it for it in self._items if it.ok]
        if not ok_items:
            QMessageBox.warning(self, "批量导出", "没有可导出的图片（全部加载失败）。")
            return

        suggested = ""
        if self._current and self._current.ok:
            suggested = os.path.dirname(self._current.source_path)
        if not suggested:
            suggested = os.path.expanduser("~")

        dlg = BatchExportDialog(suggested_dir=suggested, parent=self)
        if dlg.exec() != BatchExportDialog.Accepted:
            return
        opts = dlg.values()
        if not opts["out_dir"]:
            QMessageBox.warning(self, "批量导出", "请选择输出目录。")
            return

        default_cfg, by_cat = self.watermark_panel.configs_for_export()
        if not opts["per_category"]:
            by_cat = {}
        export_items = ok_items

        self._set_busy(True, f"正在导出 {len(export_items)} 张…")
        self._progress.setVisible(True)
        self._progress.setRange(0, len(export_items))
        self._progress.setValue(0)
        self._progress.setFormat("导出 %v/%m")

        self._export_worker = BatchExportWorker(
            export_items, by_cat, default_cfg,
            out_dir=opts["out_dir"], fmt=opts["ext"],
            quality=opts["quality"], exif_mode=opts["exif_mode"],
            max_side=opts["max_side"], naming=opts["naming"],
            max_bytes=opts["max_bytes"],
            parent=self,
        )
        self._export_worker.progress.connect(self._on_export_progress)
        self._export_worker.item_failed.connect(self._on_export_item_failed)
        self._export_worker.finished_all.connect(self._on_export_finished)
        self._export_worker.start()

    def _on_export_progress(self, i, total, out_path):
        self._progress.setValue(i + 1)
        self.lbl_status.setText(f"导出 {i + 1}/{total}: {os.path.basename(out_path)}")

    def _on_export_item_failed(self, i, msg):
        self.lbl_status.setText(f"第 {i + 1} 张导出失败: {msg}")

    def _on_export_finished(self, ok, fail):
        self._set_busy(False)
        self._progress.setVisible(False)
        if fail == 0:
            QMessageBox.information(self, "批量导出完成", f"成功导出 {ok} 张图片。")
            self.lbl_status.setText(f"批量导出完成：{ok} 张")
        else:
            QMessageBox.warning(self, "批量导出完成",
                                f"成功 {ok} 张，失败 {fail} 张。")
            self.lbl_status.setText(f"导出完成：成功 {ok}，失败 {fail}")

    # ---------- 持久化与预设 ----------
    def _settings(self):
        from PySide6.QtCore import QSettings
        return QSettings(ORG, APP)

    def _restore_last_config(self):
        raw = self._settings().value("last_config", "")
        if not raw:
            return
        try:
            data = json.loads(raw)
            # 兼容旧版：旧版是单个 WatermarkConfig dict
            if "configs" in data:
                self.watermark_panel.from_persist(data)
            else:
                cfg = WatermarkConfig.from_dict(data)
                self.watermark_panel.apply_config(cfg)
        except Exception:
            pass

    def closeEvent(self, event):
        if self._settings_ready:
            try:
                data = self.watermark_panel.to_persist()
                self._settings().setValue("last_config", json.dumps(data, ensure_ascii=False))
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
        presets[name] = self.watermark_panel.to_persist()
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
                data = presets[name]
                if isinstance(data, dict) and "configs" in data:
                    self.watermark_panel.from_persist(data)
                else:
                    self.watermark_panel.apply_config(WatermarkConfig.from_dict(data))
                self.lbl_status.setText(f"已加载预设: {name}")
            except Exception as e:
                QMessageBox.warning(self, "加载预设失败", str(e))
