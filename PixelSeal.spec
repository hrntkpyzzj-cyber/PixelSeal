# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置

打包命令：
    pyinstaller --noconfirm PixelSeal.spec
"""
import sys
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

# pillow_heif: 需要收集 heif 解码器 DLL 与子模块
for d, b, h in [collect_all("pillow_heif")]:
    datas += d
    binaries += b
    hiddenimports += h

# rawpy: 需要带 libraw 动态库
for d, b, h in [collect_all("rawpy")]:
    datas += d
    binaries += b
    hiddenimports += h

# Pillow 插件
for d, b, h in [collect_all("PIL")]:
    datas += d
    binaries += b
    hiddenimports += h

# 图标资源（窗口图标运行时加载）
datas += [
    ("app/resources/PixelSeal.ico", "app/resources"),
    ("app/resources/PixelSeal.png", "app/resources"),
]


block_cipher = None

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + [
        "pillow_heif",
        "rawpy",
        "exifread",
        "PIL.ImageQt",
        "PIL.ImageCms",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "pandas",
        "PyQt5",
        "PyQt6",
    ],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="PixelSeal",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,        # 窗口模式，不显示控制台
    disable_windowed_traceback=False,
    icon="app/resources/PixelSeal.ico",
)
