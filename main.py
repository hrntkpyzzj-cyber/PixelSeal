# -*- coding: utf-8 -*-
"""PixelSeal 程序入口"""
import os
import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

# 注册 pillow-heif，使 Pillow 支持 HEIC/AVIF
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception as _e:
    print("pillow-heif 未启用:", _e)

from app.ui.main_window import MainWindow
from app.ui.styles import IOS_LIGHT_QSS, apply_light_palette


def _resource_path(rel: str) -> str:
    """兼容 PyInstaller 打包前后的资源定位"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PixelSeal")
    app.setWindowIcon(QIcon(_resource_path(os.path.join("app", "resources", "PixelSeal.ico"))))
    apply_light_palette(app)
    app.setStyleSheet(IOS_LIGHT_QSS)
    win = MainWindow()
    win.setWindowIcon(QIcon(_resource_path(os.path.join("app", "resources", "PixelSeal.ico"))))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
