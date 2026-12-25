# -*- coding: utf-8 -*-
"""批量图片列表组件

以图标 + 文件名 + 比例标签的形式展示批量导入的图片：
- 缩略图（左）
- 文件名（右上，省略号）
- 比例类别 + 尺寸 + 状态（右下）

支持单选/多选、切换当前预览图片、右键菜单移除、
拖入新图片等。当前选中项变化时发出 currentChanged 信号。
"""
from __future__ import annotations

from typing import List, Optional

from PIL import Image, ImageQt
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect
from PySide6.QtGui import (
    QPixmap, QImage, QAction, QPainter, QColor, QFont, QPen,
)
from PySide6.QtWidgets import (
    QWidget, QListWidget, QListWidgetItem, QAbstractItemView,
    QVBoxLayout, QHBoxLayout, QLabel, QMenu, QStyledItemDelegate,
    QStyle, QStyleOptionViewItem, QSizePolicy,
)

from ..batch_worker import BatchItem


# 角色：存 QPixmap、存 BatchItem
ROLE_PIXMAP = Qt.UserRole + 1
ROLE_ITEM = Qt.UserRole + 2


class BatchListWidget(QWidget):
    """批量图片列表：封装 QListWidget + 自绘 delegate"""

    currentChanged = Signal(object)   # BatchItem | None
    itemsChanged = Signal()           # 列表内容变化（增删）
    requestRemove = Signal(list)      # 要移除的 BatchItem 列表

    THUMB_W = 96
    THUMB_H = 64
    ROW_H = 78

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: List[BatchItem] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        self._header = QLabel("批量图片列表")
        self._header.setObjectName("SectionHeader")
        self._count_label = QLabel("0 张")
        self._count_label.setObjectName("PathLabel")
        head = QHBoxLayout()
        head.setContentsMargins(4, 0, 4, 0)
        head.addWidget(self._header)
        head.addStretch(1)
        head.addWidget(self._count_label)
        root.addLayout(head)

        self._list = QListWidget()
        self._list.setAcceptDrops(False)
        self._list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._list.setUniformItemSizes(True)
        self._list.setSpacing(2)
        self._list.setDragEnabled(False)
        self._list.setDropIndicatorShown(False)
        self._list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._list.setItemDelegate(_BatchItemDelegate(self._list))
        self._list.setUniformItemSizes(True)
        self._list.setIconSize(QSize(self.THUMB_W, self.THUMB_H))
        self._list.currentRowChanged.connect(self._on_row_changed)
        self._list.customContextMenuRequested.connect(self._on_context_menu)
        root.addWidget(self._list, 1)

        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

    # ---------- 公共 API ----------
    def set_items(self, items: List[BatchItem]):
        self._items = list(items)
        self._rebuild()
        self.itemsChanged.emit()
        if self._items:
            self._list.setCurrentRow(0)

    def append_items(self, items: List[BatchItem]):
        before = len(self._items)
        self._items.extend(items)
        for it in items:
            self._append_row(it)
        self._update_count()
        if before == 0 and self._items:
            self._list.setCurrentRow(0)
        self.itemsChanged.emit()

    def update_item(self, item: BatchItem):
        """单个 BatchItem 加载完成后刷新对应行"""
        for i, it in enumerate(self._items):
            if it is item:
                row = i
                break
        else:
            return
        # 更新该行数据
        lw_item = self._list.item(row)
        if lw_item is not None:
            lw_item.setData(ROLE_ITEM, item)
            pixmap = _item_pixmap(item)
            if pixmap is not None:
                lw_item.setData(ROLE_PIXMAP, pixmap)
            lw_item.setSizeHint(QSize(0, self.ROW_H))
            # 触发重绘
            idx = self._list.indexFromItem(lw_item)
            self._list.update(idx)
        self._update_count()

    def all_items(self) -> List[BatchItem]:
        return list(self._items)

    def selected_items(self) -> List[BatchItem]:
        rows = sorted({idx.row() for idx in self._list.selectedIndexes()})
        return [self._items[r] for r in rows if 0 <= r < len(self._items)]

    def current_item(self) -> Optional[BatchItem]:
        row = self._list.currentRow()
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def remove_selected(self):
        selected = self.selected_items()
        if not selected:
            return
        keep = [it for it in self._items if it not in set(id(s) for s in selected)]
        # 上面比较 id 不对，改回基于对象引用
        sel_ids = {id(s) for s in selected}
        keep = [it for it in self._items if id(it) not in sel_ids]
        self._items = keep
        self._rebuild()
        self.itemsChanged.emit()
        if self._items and self._list.currentRow() < 0:
            self._list.setCurrentRow(0)

    def clear(self):
        self._items = []
        self._rebuild()
        self.itemsChanged.emit()

    def count(self) -> int:
        return len(self._items)

    # ---------- 内部 ----------
    def _rebuild(self):
        self._list.clear()
        for it in self._items:
            self._append_row(it)
        self._update_count()

    def _append_row(self, item: BatchItem):
        lw_item = QListWidgetItem()
        lw_item.setData(ROLE_ITEM, item)
        pixmap = _item_pixmap(item)
        if pixmap is not None:
            lw_item.setData(ROLE_PIXMAP, pixmap)
        lw_item.setSizeHint(QSize(0, self.ROW_H))
        self._list.addItem(lw_item)

    def _update_count(self):
        n = len(self._items)
        ok = sum(1 for it in self._items if it.ok)
        if n == ok:
            self._count_label.setText(f"{n} 张")
        else:
            self._count_label.setText(f"{ok}/{n} 张")

    def _on_row_changed(self, row: int):
        if 0 <= row < len(self._items):
            self.currentChanged.emit(self._items[row])
        else:
            self.currentChanged.emit(None)

    def _on_context_menu(self, pos: QPoint):
        menu = QMenu(self._list)
        act_remove = QAction("移除选中", menu)
        act_remove.triggered.connect(self.remove_selected)
        menu.addAction(act_remove)
        act_clear = QAction("清空列表", menu)
        act_clear.triggered.connect(self.clear)
        menu.addAction(act_clear)
        menu.exec(self._list.viewport().mapToGlobal(pos))


def _item_pixmap(item: BatchItem) -> Optional[QPixmap]:
    """把 BatchItem.thumb 转成 QPixmap（缓存到 item 上）"""
    if item.thumb is None:
        return None
    # 直接转，delegate 里会按 THUMB_W/H 缩放绘制
    try:
        disp = item.thumb
        if disp.mode not in ("RGB", "RGBA"):
            disp = disp.convert("RGB")
        qimg = ImageQt.ImageQt(disp)
        return QPixmap.fromImage(qimg)
    except Exception:
        return None


class _BatchItemDelegate(QStyledItemDelegate):
    """自绘每一行：缩略图 + 文件名 + 比例标签 + 状态"""

    PAD = 8

    def sizeHint(self, option, index):
        return QSize(option.rect.width() or 300, BatchListWidget.ROW_H)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        painter.save()
        # 背景：选中/悬停
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor("#E9E9EB"))
        elif option.state & QStyle.State_MouseOver:
            painter.fillRect(option.rect, QColor("#F2F2F7"))

        item: BatchItem = index.data(ROLE_ITEM)
        rect = option.rect
        thumb_area = QRect(
            rect.left() + self.PAD,
            rect.top() + (rect.height() - BatchListWidget.THUMB_H) // 2,
            BatchListWidget.THUMB_W,
            BatchListWidget.THUMB_H,
        )

        # 缩略图边框 + 占位
        painter.setPen(QPen(QColor("#E5E5EA"), 1))
        painter.setBrush(QColor("#F2F2F7"))
        painter.drawRoundedRect(thumb_area, 4, 4)

        pixmap: Optional[QPixmap] = index.data(ROLE_PIXMAP)
        if pixmap is not None and not pixmap.isNull():
            scaled = pixmap.scaled(
                BatchListWidget.THUMB_W - 4, BatchListWidget.THUMB_H - 4,
                Qt.KeepAspectRatio, Qt.SmoothTransformation,
            )
            x = thumb_area.left() + 2 + (thumb_area.width() - 4 - scaled.width()) // 2
            y = thumb_area.top() + 2 + (thumb_area.height() - 4 - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
        else:
            painter.setPen(QColor("#C7C7CC"))
            font = QFont(); font.setPointSize(8)
            painter.setFont(font)
            painter.drawText(thumb_area, Qt.AlignCenter, "无图")

        # 文件名 + 信息
        text_left = thumb_area.right() + 10
        text_w = rect.right() - text_left - self.PAD
        if item is not None:
            # 文件名
            painter.setPen(QColor("#1C1C1E"))
            font = QFont(); font.setPointSize(9); font.setBold(True)
            painter.setFont(font)
            name = item.filename
            metrics = painter.fontMetrics()
            elided = metrics.elidedText(name, Qt.ElideRight, text_w)
            painter.drawText(
                QRect(text_left, rect.top() + 8, text_w, 18),
                Qt.AlignLeft | Qt.AlignVCenter, elided,
            )
            # 第二行：比例 + 尺寸
            painter.setPen(QColor("#8E8E93"))
            font2 = QFont(); font2.setPointSize(8)
            painter.setFont(font2)
            if item.ok and item.aspect is not None:
                a = item.aspect
                info2 = f"{a.category.value} · {a.width}×{a.height}"
            else:
                info2 = "—"
            painter.drawText(
                QRect(text_left, rect.top() + 28, text_w, 16),
                Qt.AlignLeft | Qt.AlignVCenter, info2,
            )
            # 第三行：状态
            if item.error:
                painter.setPen(QColor("#FF3B30"))
                status = "加载失败"
            elif item.ok:
                painter.setPen(QColor("#34C759"))
                status = "就绪"
            else:
                painter.setPen(QColor("#8E8E93"))
                status = "—"
            painter.drawText(
                QRect(text_left, rect.top() + 46, text_w, 16),
                Qt.AlignLeft | Qt.AlignVCenter, status,
            )
        painter.restore()
