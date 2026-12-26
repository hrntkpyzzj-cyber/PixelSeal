<div align="center">
  <img src="app/resources/PixelSeal.png" width="144" alt="PixelSeal 图标">
  <h1>PixelSeal 图片加水印</h1>
  <p>一款本地运行的桌面图片水印工具，支持文本、图片及图文组合水印。</p>
  <p><strong>第一代（v1.1）</strong> · 基于 v1.0.0 更新 · 2026-12-27 发布</p>

  ![版本](https://img.shields.io/badge/version-v1.1%20%E7%AC%AC%E4%B8%80%E4%BB%A3-0A84FF?style=flat-square)
  ![平台](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?style=flat-square)
  ![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
  ![GUI](https://img.shields.io/badge/GUI-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)
</div>

PixelSeal 是一款面向摄影、自媒体和日常图片处理的桌面水印工具。它可以同时添加文本水印和图片水印，并提供批量加水印、按画面比例分组配置、逐张预览和批量导出能力。

当前版本为 **第一代 v1.1**（在 v1.0.0 基础上更新），界面分为五个区域：① 顶部工具栏　② 批量图片列表　③ 原图预览　④ 加水印后实时预览　⑤ 水印调整面板，对应下图的蓝色编号。

所有图片均在本机处理，不会上传到网络。

![PixelSeal 主界面（带分区标注）](docs/images/main-window-annotated.png)

*主界面分区：① 顶部工具栏　② 批量图片列表　③ 原图预览　④ 加水印后实时预览　⑤ 水印调整面板*

> 更完整的图文介绍（含各窗口区域详解、导出选项解释、超大图优化与效果示例）见 [docs/introduction.md](docs/introduction.md)。
> v1.1 相对 v1.0.0 的变更见 [v1.1 更新说明](docs/v1.1-update.md)。

## 功能

| 能力 | 说明 |
| --- | --- |
| 批量加水印 | 一次导入多张图片，逐张预览水印效果，一键批量导出 |
| 画面比例分组 | 自动识别横图/竖图/方图/宽屏/长图，可为不同比例分别设置水印位置与参数 |
| 逐张预览 | 左侧批量列表显示缩略图与比例标签，点击任意张即时查看原图与加水印后对比 |
| 文本水印 | 自定义文本、颜色、描边、透明度、旋转角度和相对大小 |
| 图片水印 | 导入 PNG、JPG、WebP、GIF 等图片作为水印，并调整透明度、角度和大小 |
| 图文组合 | 文本与图片可作为整体定位，也可分别设置位置；支持左右或上下布局 |
| 精确排版 | 支持九宫格锚点、自定义 X/Y 坐标和边距设置 |
| 实时预览 | 调整参数时即时预览，并支持缩放、拖拽平移和 1:1 查看 |
| 批量导出 | 选择输出目录、格式、压缩质量、EXIF 隐私、命名规则后批量导出 |
| 超大图优化 | JPEG 低采样解码 + 显示图与全分辨率原图分离，可导入/导出上亿像素图片 |
| 元信息读取 | 展示文件、图像、色彩、EXIF 拍摄参数和 GPS 信息 |
| 隐私控制 | 导出时可保留 EXIF、仅移除 GPS，或完全移除 EXIF |
| 预设管理 | 保存常用水印配置（含各比例分组），并在之后快速复用 |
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
2. 下载最新版 `v1.1` 的 `PixelSeal.exe`（旧版 `v1.0.0` 仍保留在 Releases 中，可按需回退）。
3. 双击运行，不需要另外安装 Python。

当前发布的 Windows 程序尚未进行代码签名。如果系统出现 SmartScreen 提示，请先确认文件来自本仓库，再选择“更多信息”并继续运行。

## 基本流程

1. 点击“批量导入”（或 `Ctrl+O`），可多选图片；也可直接把图片拖入窗口。导入窗口会记住上一次成功导入所在的文件夹。
2. 左侧批量列表会显示每张图的缩略图、文件名与画面比例（横图/竖图/方图等）。
3. 点击列表中任意一张，中间区域即时显示该图的原图与加水印后预览。
4. 在右侧“水印调整”面板：
   - 关闭“按画面比例分组配置”：所有图片共用一份水印参数。
   - 开启后：可在“当前编辑”下拉框切换横图/竖图/方图等，分别为每种比例设置独立水印位置与文字。
5. 点击“批量导出”（`Ctrl+E`），选择输出目录、格式、压缩质量、EXIF 隐私、最长边、命名规则后开始导出。
   - **“图片质量”默认 100%（最高画质）**，只控制 JPG/WebP/HEIC/AVIF 的压缩程度，95% 也属于高画质；它不是缩放比例，PNG/TIF/BMP 为无损格式不受影响。想缩小图片请设置“最长边”。
   - **“文件大小上限”**（v1.1 新增，仅批量导出）：按每张图片分别限制输出体积，默认 20 MB；启用后 JPG/WebP/HEIC/AVIF 会通过逐步降低画质尝试达标，不自动缩小尺寸；PNG/TIF/BMP 无损格式勾选后会导出失败，需先关闭该限制。详见 [v1.1 更新说明](docs/v1.1-update.md)。
6. 如需重复使用相同参数，可先保存为预设（预设会一并保存各比例分组配置）。

**关于超大图片**：列表里只保留显示尺寸的工作图（最长边 1600px），导出时再从原文件逐张加载全分辨率图像。因此一次导入很多张大图也不会占满内存；JPEG 会先以低采样解码，1 亿像素左右的图片通常几秒内即可导入。原文件尺寸仍会显示在图片名称旁边。

常用快捷键：

- `Ctrl+O`：批量导入图片
- `Ctrl+E`：批量导出图片

### 画面比例分类规则

| 类别 | 判定（宽:高 ratio = width/height） |
| --- | --- |
| 方图 | 0.92 ≤ ratio ≤ 1.08 |
| 横图 | 1.08 < ratio < 2.0 |
| 宽屏/全景 | ratio ≥ 2.0 |
| 竖图 | 0.5 < ratio < 0.92 |
| 长图 | ratio ≤ 0.5 |

## 源码运行

推荐使用 Windows 10/11 和 Python 3.11。

```powershell
git clone https://github.com/hrntkpyzzj-cyber/PixelSeal.git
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
│  ├─ aspect_ratio.py      # 画面比例分类（横图/竖图/方图等）
│  ├─ batch_worker.py      # 批量加载与批量导出后台线程
│  ├─ metadata.py          # 文件、图像、色彩与 EXIF 信息读取
│  ├─ watermark.py         # 文本/图片水印渲染与组合布局
│  ├─ workers.py           # 预览底图生成与单图加载线程
│  ├─ html_report.py       # HTML 元信息报告模块
│  ├─ resources/           # 图标资源
│  └─ ui/                  # PySide6 界面组件
│     ├─ main_window.py        # 主窗口：批量列表 + 原图/预览 + 水印面板
│     ├─ batch_list_view.py    # 批量图片列表（缩略图 + 比例标签）
│     ├─ batch_export_dialog.py# 批量导出对话框
│     ├─ watermark_panel.py    # 水印调整面板（支持按比例分组配置）
│     ├─ image_view.py         # 可缩放图像视图
│     ├─ export_dialog.py     # 单图导出对话框
│     ├─ info_panel.py         # 图片信息面板
│     └─ styles.py             # iOS 浅色主题样式
├─ docs/
│  ├─ introduction.md      # 带图片的项目介绍文档
│  ├─ v1.1-update.md       # v1.1 相对 v1.0.0 的更新说明
│  └─ images/              # 界面截图与效果示例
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
