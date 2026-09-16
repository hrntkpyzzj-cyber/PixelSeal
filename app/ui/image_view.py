# -*- coding: utf-8 -*-
"""可缩放图像视图 - 支持滚轮缩放、拖拽平移、双击适应窗口"""
from __future__ import annotations

from typing import Optional

from PIL import Image, ImageQt
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QPixmap, QImage, QPainter, QWheelEvent, QMouseEvent,
    QCursor, QFont, QColor,
)
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QSizePolicy


class ImageView(QGraphicsView):
    """可缩放、可平移的图像查看器"""

    zoomChanged = Signal()

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self._title = title

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        self._original_pixmap: Optional[QPixmap] = None
        self._zoom = 1.0  # 当前缩放倍数

        self.setRenderHints(
            QPainter.Antialiasing
            | QPainter.SmoothPixmapTransform
            | QPainter.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._show_placeholder()

    # ---------- 占位 ----------
    def _show_placeholder(self):
        self._scene.clear()
        self._pixmap_item = None
        self._original_pixmap = None
        self._zoom = 1.0
        self._scene.addText(
            f"  {self._title}\n\n  尚未加载图像  ",
            QFont(),
        ).setDefaultTextColor(QColor("#C7C7CC"))

    def has_image(self) -> bool:
        return self._original_pixmap is not None and not self._original_pixmap.isNull()

    # ---------- 设置图像 ----------
    def set_image(self, image: Optional[Image.Image], keep_view: bool = False):
        if image is None:
            self._show_placeholder()
            return

        disp = image
        if image.mode not in ("RGB", "RGBA"):
            disp = image.convert("RGBA")
        try:
            qimg = ImageQt.ImageQt(disp)
            pixmap = QPixmap.fromImage(qimg)
        except Exception:
            self._show_placeholder()
            return

        self._set_pixmap(pixmap, keep_view)

    def set_pixmap_direct(self, pixmap: QPixmap, keep_view: bool = False):
        """直接设置 QPixmap（用于优化路径）"""
        if pixmap.isNull():
            self._show_placeholder()
            return
        self._set_pixmap(pixmap, keep_view)

    def _set_pixmap(self, pixmap: QPixmap, keep_view: bool):
        # keep_view 时保留当前缩放与视图中心（场景坐标），刷新同尺寸预览时不打断用户
        keep_transform = None
        keep_center = None
        if keep_view and self.has_image():
            keep_transform = self.transform()
            keep_center = self.mapToScene(self.viewport().rect().center())

        self._scene.clear()
        self._original_pixmap = pixmap
        self._pixmap_item = self._scene.addPixmap(pixmap)
        self._pixmap_item.setTransformationMode(Qt.SmoothTransformation)
        self._pixmap_item.setShapeMode(QGraphicsPixmapItem.BoundingRectShape)

        if keep_transform is not None and keep_center is not None:
            self.setTransform(keep_transform)
            self.centerOn(keep_center)
            self._zoom = self.transform().m11()
        else:
            self._fit_to_window()
        self.zoomChanged.emit()

    # ---------- 缩放 ----------
    def _fit_to_window(self):
        if not self.has_image():
            return
        self.resetTransform()
        self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)
        self._zoom = self.transform().m11()
        self.zoomChanged.emit()

    def _actual_size(self):
        if not self.has_image():
            return
        self.resetTransform()
        self._zoom = 1.0
        self.zoomChanged.emit()

    def zoom_by(self, factor: float):
        if not self.has_image():
            return
        new_zoom = self._zoom * factor
        # 限制范围
        new_zoom = max(0.1, min(new_zoom, 20.0))
        if new_zoom == self._zoom:
            return
        self.scale(factor, factor)
        self._zoom = new_zoom
        self.zoomChanged.emit()

    def zoom_to(self, zoom: float):
        if not self.has_image():
            return
        zoom = max(0.1, min(zoom, 20.0))
        if zoom == self._zoom:
            return
        self.resetTransform()
        self.scale(zoom, zoom)
        self._zoom = zoom
        self.zoomChanged.emit()

    def current_zoom(self) -> float:
        return self._zoom

    # ---------- 事件 ----------
    def wheelEvent(self, event: QWheelEvent):
        if not self.has_image():
            return
        # 以鼠标位置为中心缩放
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.zoom_by(factor)
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if not self.has_image():
            return
        if event.button() == Qt.LeftButton:
            # 双击切换：适应窗口 ↔ 实际大小
            if abs(self._zoom - 1.0) < 0.01:
                self._fit_to_window()
            else:
                self._actual_size()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    # ---------- 适配 ----------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 窗口大小变化时，如果正在适应窗口模式则重新适配
        # 但我们改为手动控制，不自动适配，避免干扰用户缩放
