# -*- coding: utf-8 -*-
"""把图片元信息导出为 HTML 报告"""
from __future__ import annotations

import base64
import html
import os
import time
from typing import Optional

from PIL import Image

from .image_loader import LoadedImage
from .metadata import ImageInfo, MetadataReader


_HTML_TPL = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>图片信息报告 - {title}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    background: #1e1e1e; color: #e0e0e0; margin: 0; padding: 24px;
  }}
  .header {{
    border-bottom: 2px solid #007acc; padding-bottom: 12px; margin-bottom: 20px;
  }}
  .header h1 {{ color: #4ec9b0; margin: 0 0 6px 0; font-size: 22px; }}
  .header .meta {{ color: #9cdcfe; font-size: 13px; }}
  .layout {{ display: flex; gap: 20px; align-items: flex-start; }}
  .preview {{
    flex: 0 0 360px; background: #252526; border: 1px solid #3c3c3c;
    border-radius: 8px; padding: 12px; text-align: center;
  }}
  .preview img {{ max-width: 100%; max-height: 320px; border-radius: 4px; }}
  .preview .ph {{ color: #666; padding: 60px 0; }}
  .info {{ flex: 1; min-width: 0; }}
  .group {{
    background: #252526; border: 1px solid #3c3c3c; border-radius: 8px;
    margin-bottom: 14px; overflow: hidden;
  }}
  .group-title {{
    background: #2d2d2d; color: #4ec9b0; font-weight: bold;
    padding: 8px 14px; border-bottom: 1px solid #3c3c3c;
  }}
  .group table {{ width: 100%; border-collapse: collapse; }}
  .group td {{
    padding: 6px 14px; border-bottom: 1px solid #2a2a2a;
    vertical-align: top; word-break: break-all;
  }}
  .group td.k {{ color: #9cdcfe; width: 30%; }}
  .group tr:last-child td {{ border-bottom: none; }}
  .group tr:nth-child(even) {{ background: #1e1e1e; }}
  .footer {{
    margin-top: 20px; padding-top: 12px; border-top: 1px solid #333;
    color: #666; font-size: 12px; text-align: center;
  }}
</style>
</head>
<body>
  <div class="header">
    <h1>图片信息报告</h1>
    <div class="meta">{file_name} · 生成于 {gen_time}</div>
  </div>
  <div class="layout">
    <div class="preview">{preview}</div>
    <div class="info">{groups}</div>
  </div>
  <div class="footer">由 图片加水印 程序生成</div>
</body>
</html>
"""


def _preview_html(loaded: LoadedImage) -> str:
    """生成内嵌预览图（base64），失败返回占位"""
    try:
        img = loaded.image.copy()
        # 缩小预览
        max_side = 640
        w, h = img.size
        if max(w, h) > max_side:
            ratio = max_side / max(w, h)
            img = img.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.LANCZOS)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA")
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (30, 30, 30))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        import io
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f'<img src="data:image/jpeg;base64,{b64}" alt="预览">'
    except Exception as e:
        return f'<div class="ph">预览生成失败<br>{html.escape(str(e))}</div>'


def _groups_html(info: ImageInfo) -> str:
    parts = []
    for g in info.groups:
        if not g.items:
            continue
        rows = "".join(
            f'<tr><td class="k">{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>'
            for k, v in g.items
        )
        parts.append(
            f'<div class="group"><div class="group-title">{html.escape(g.title)}</div>'
            f'<table>{rows}</table></div>'
        )
    return "".join(parts) if parts else '<div class="group"><div class="group-title">无信息</div></div>'


def generate_report(loaded: LoadedImage, info: Optional[ImageInfo] = None) -> str:
    """生成 HTML 报告字符串"""
    if info is None:
        info = MetadataReader.read(loaded)
    file_name = html.escape(os.path.basename(loaded.source_path))
    gen_time = time.strftime("%Y-%m-%d %H:%M:%S")
    return _HTML_TPL.format(
        title=file_name,
        file_name=file_name,
        gen_time=gen_time,
        preview=_preview_html(loaded),
        groups=_groups_html(info),
    )


def save_report(loaded: LoadedImage, out_path: str, info: Optional[ImageInfo] = None) -> str:
    """生成并保存 HTML 报告到文件，返回路径"""
    html_str = generate_report(loaded, info)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_str)
    return out_path
