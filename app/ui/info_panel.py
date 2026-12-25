# -*- coding: utf-8 -*-
"""图片信息面板：分组显示元信息，不独立滚动"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTreeWidget, QTreeWidgetItem,
    QSizePolicy, QStackedWidget, QAbstractItemView,
)

from ..metadata import ImageInfo


class InfoPanel(QWidget):
    """以树形展示图片信息分组，内容自适应高度"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        title = QLabel("图片信息")
        title.setObjectName("TitleLabel")
        self._title_label = title
        layout.addWidget(title)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self._placeholder = QLabel("尚未导入图片\n\n点击工具栏“导入图片”\n或按 Ctrl+O")
        self._placeholder.setObjectName("PlaceholderLabel")
        self._placeholder.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self._placeholder)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["项目", "值"])
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setWordWrap(False)
        self.tree.setItemsExpandable(False)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setFocusPolicy(Qt.NoFocus)
        self.tree.setSelectionMode(QAbstractItemView.NoSelection)
        # 关键：关闭独立滚动，让内容高度自适应
        self.tree.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        cl.addWidget(self.tree)
        self.stack.addWidget(content)

        self.stack.setCurrentIndex(0)
        layout.addWidget(self.stack)

    def hide_title(self):
        """隐藏自身标题（用于放入可折叠分区时避免标题重复）"""
        self._title_label.setVisible(False)

    def show_info(self, info: Optional[ImageInfo]):
        self.tree.clear()
        if info is None or not info.groups:
            self._placeholder.setText("未能读取图片信息")
            self.stack.setCurrentIndex(0)
            return

        for group in info.groups:
            if not group.items:
                continue
            top = QTreeWidgetItem([group.title, ""])
            for col in range(2):
                top.setForeground(col, QColor("#007AFF"))
                f = top.font(col)
                f.setBold(True)
                f.setPointSize(f.pointSize() + 1)
                top.setFont(col, f)
            for k, v in group.items:
                child = QTreeWidgetItem([str(k), str(v)])
                child.setForeground(0, QColor("#8E8E93"))
                child.setForeground(1, QColor("#1C1C1E"))
                child.setToolTip(1, str(v))
                top.addChild(child)
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)

        self.tree.resizeColumnToContents(0)
        self.tree.resizeColumnToContents(1)

        # 自适应内容高度
        self._resize_tree_to_content()
        self.stack.setCurrentIndex(1)

    def _resize_tree_to_content(self):
        """根据内容行数计算 tree 的固定高度，禁止内部滚动"""
        row_count = 0
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            row_count += 1  # 组标题行
            row_count += item.childCount()
        # 每行约 24px 高 + 头部
        header_h = self.tree.header().height() if self.tree.header() and not self.tree.header().isHidden() else 0
        total = header_h + row_count * 26 + 4
        self.tree.setFixedHeight(total)
        # 外层栈也跟着自适应
        self.stack.setFixedHeight(total + self.tree.y() + self.tree.frameWidth() * 2)

    def clear_info(self):
        self.tree.clear()
        self.tree.setFixedHeight(30)
        self.stack.setFixedHeight(30)
        self._placeholder.setText("尚未导入图片\n\n点击工具栏“导入图片”\n或按 Ctrl+O")
        self.stack.setCurrentIndex(0)
