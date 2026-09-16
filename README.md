<div align="center">
  <img src="app/resources/PixelSeal.png" width="144" alt="PixelSeal 图标">
  <h1>PixelSeal 图片加水印</h1>
  <p>一款本地运行的桌面图片水印工具，支持文本、图片及图文组合水印。</p>

  ![平台](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?style=flat-square)
  ![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
  ![GUI](https://img.shields.io/badge/GUI-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)
</div>

PixelSeal 是一款面向摄影、自媒体和日常图片处理的桌面水印工具。它可以同时添加文本水印和图片水印，并提供实时预览、灵活定位、EXIF 隐私控制和多格式导出。

所有图片均在本机处理，不会上传到网络。

## 功能

| 能力 | 说明 |
| --- | --- |
| 文本水印 | 自定义文本、颜色、描边、透明度、旋转角度和相对大小 |
| 图片水印 | 导入 PNG、JPG、WebP、GIF 等图片作为水印，并调整透明度、角度和大小 |
| 图文组合 | 文本与图片可作为整体定位，也可分别设置位置；支持左右或上下布局 |
| 精确排版 | 支持九宫格锚点、自定义 X/Y 坐标和边距设置 |
| 实时预览 | 调整参数时即时预览，并支持缩放、拖拽平移和 1:1 查看 |
| 元信息读取 | 展示文件、图像、色彩、EXIF 拍摄参数和 GPS 信息 |
| 隐私控制 | 导出时可保留 EXIF、仅移除 GPS，或完全移除 EXIF |
| 导出控制 | 支持格式、质量和最长边尺寸设置 |
| 预设管理 | 保存常用水印配置，并在之后快速复用 |
| 本地处理 | 不依赖云端，不向外部服务器发送图片或元数据 |

## 图片格式

**导入格式**

- 常见图片：JPG/JPEG、PNG、BMP、TIFF/TIF、WebP、GIF、ICO、TGA
- 现代格式：HEIC/HEIF、AVIF
- RAW：CR2、CR3、NEF、ARW、RAF、ORF、RW2、PEF、DNG、RWL、SRW
- 图层文件：PSD（读取合并后的预览图）

**导出格式**

- JPG/JPEG、PNG、WebP、TIFF/TIF、BMP、HEIC、AVIF

> RAW 和 PSD 可作为输入，但导出时会转换成普通位图格式。GIF 动画不会保留，只处理当前加载的静态画面。

## 下载使用

1. 打开本仓库的 **Releases** 页面。
2. 下载最新的 `PixelSeal.exe`。
3. 双击运行，不需要另外安装 Python。

当前发布的 Windows 程序尚未进行代码签名。如果系统出现 SmartScreen 提示，请先确认文件来自本仓库，再选择“更多信息”并继续运行。

## 基本流程

1. 点击“导入图片”，或直接把图片拖入窗口。
2. 在右侧启用文本水印和/或图片水印。
3. 调整位置、透明度、旋转角度、大小、颜色或描边。
4. 点击“导出图片”，选择格式、质量、尺寸和 EXIF 处理方式。
5. 如需重复使用相同参数，可先保存为预设。

常用快捷键：

- `Ctrl+O`：导入图片
- `Ctrl+E`：导出图片

## 源码运行

推荐使用 Windows 10/11 和 Python 3.11。

```powershell
git clone https://github.com/<YOUR_USERNAME>/PixelSeal.git
cd PixelSeal

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

如果使用已激活的虚拟环境，也可以直接执行：

```powershell
python main.py
```

## 打包 Windows 程序

项目已提供 PyInstaller 配置文件 `PixelSeal.spec`：

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm PixelSeal.spec
```

打包完成后，程序位于：

```text
dist/PixelSeal.exe
```

由于程序包含 Qt、图像编解码器和 RAW 支持，最终文件体积会比较大，打包也可能需要几分钟。

## 项目结构

```text
.
├─ main.py                 # 程序入口
├─ app/
│  ├─ image_loader.py      # 图片加载、格式识别与导出
│  ├─ metadata.py          # 文件、图像、色彩与 EXIF 信息读取
│  ├─ watermark.py         # 文本/图片水印渲染与组合布局
│  ├─ workers.py           # 后台加载与导出线程
│  ├─ html_report.py       # HTML 元信息报告模块
│  ├─ resources/           # 图标资源
│  └─ ui/                  # PySide6 界面组件
├─ PixelSeal.html          # 浏览器界面原型，不是桌面程序入口
├─ PixelSeal.spec          # PyInstaller 打包配置
├─ requirements.txt        # Python 依赖
└─ README.md
```

## 已知限制

- 当前打包版本面向 Windows 10/11，其他桌面系统尚未经过完整验证。
- HEIC/AVIF 的读写依赖 `pillow-heif` 及其编解码库。
- RAW 解码依赖 `rawpy`/LibRaw，不同相机型号的兼容性可能不同。
- PSD 仅读取合并后的预览图，不保留图层。
- 不同图片格式对 ICC、EXIF 和透明通道的支持并不完全一致，导出后建议检查元数据。
- 当前界面和错误提示以中文为主。

## 参与贡献

欢迎提交 Issue 反馈问题、建议功能或报告不兼容的图片格式。提交问题时，建议附上：

- 操作系统版本
- Python 或 PixelSeal 版本
- 复现步骤
- 报错信息
- 可公开的示例图片或格式名称

## 许可证

当前仓库尚未声明开源许可证，版权归原作者所有。如果希望允许他人复制、修改和分发代码，请在上线前选择并添加合适的 `LICENSE` 文件，例如 MIT、Apache-2.0 或 GPL-3.0。

## 致谢

本项目基于 PySide6、Pillow、pillow-heif、rawpy、exifread 和 NumPy 构建。
