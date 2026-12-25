# -*- coding: utf-8 -*-
"""水印模块 - 支持文本与图片水印自由组合（单选或同时）

支持组合模式：文本与图片捆绑在一起作为一个整体调整位置/旋转，
也可以单独调整各自的位置、外观参数。
两者可设置相对布局（左右或上下）。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


class Anchor(Enum):
    """九宫格锚点"""
    TOP_LEFT = "左上"
    TOP_CENTER = "上中"
    TOP_RIGHT = "右上"
    MID_LEFT = "左中"
    CENTER = "居中"
    MID_RIGHT = "右中"
    BOTTOM_LEFT = "左下"
    BOTTOM_CENTER = "下中"
    BOTTOM_RIGHT = "右下"
    CUSTOM = "自定义"


class Layout(Enum):
    """组合布局方向"""
    HORIZONTAL = "horizontal"   # 图片在左，文字在右
    VERTICAL = "vertical"       # 图片在上，文字在下


@dataclass
class WatermarkConfig:
    # ---- 共享定位（组合模式下使用） ----
    anchor: Anchor = Anchor.BOTTOM_RIGHT
    custom_x: float = 0.5
    custom_y: float = 0.9
    margin: float = 0.02

    # ---- 组合模式 ----
    combined_enabled: bool = True           # 文本+图片捆绑定位
    combined_layout: str = "horizontal"    # "horizontal" 或 "vertical"
    combined_gap: float = 0.015            # 文本与图片间距（相对短边）
    combined_rotation: float = 0.0         # 整体旋转

    # ---- 文本独立定位（非组合模式时使用） ----
    text_anchor: Anchor = Anchor.BOTTOM_RIGHT
    text_custom_x: float = 0.5
    text_custom_y: float = 0.9
    text_margin: float = 0.02

    # ---- 图片独立定位（非组合模式时使用） ----
    image_anchor: Anchor = Anchor.BOTTOM_RIGHT
    image_custom_x: float = 0.5
    image_custom_y: float = 0.9
    image_margin: float = 0.02

    # ---- 文本水印 ----
    text_enabled: bool = True
    text: str = "© 水印"
    text_opacity: float = 0.7
    text_rotation: float = 0.0
    text_scale: float = 0.08
    text_font_path: Optional[str] = None
    text_color: Tuple[int, int, int, int] = (255, 255, 255, 255)
    text_stroke: bool = False
    text_stroke_color: Tuple[int, int, int, int] = (0, 0, 0, 200)
    text_stroke_width: int = 2

    # ---- 图片水印 ----
    image_enabled: bool = False
    image_path: Optional[str] = None
    image_opacity: float = 0.5
    image_rotation: float = 0.0
    image_scale: float = 0.25
    # 图片水印形状裁切: original=原图 | square=正方形 | circle=圆形 | rounded=圆角方形
    image_shape: str = "original"
    _wm_image: Optional[Image.Image] = field(default=None, repr=False)

    def clone(self) -> "WatermarkConfig":
        c = WatermarkConfig(**{
            k: getattr(self, k)
            for k in self.__dataclass_fields__
            if k != "_wm_image"
        })
        c._wm_image = self._wm_image
        return c

    # ---------- 序列化（用于 QSettings 持久化/预设） ----------
    def to_dict(self) -> dict:
        d = {}
        for k in self.__dataclass_fields__:
            if k == "_wm_image":
                continue
            v = getattr(self, k)
            if isinstance(v, Anchor):
                d[k] = v.name
            elif isinstance(v, tuple):
                d[k] = list(v)
            else:
                d[k] = v
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "WatermarkConfig":
        kwargs = {}
        for k in cls.__dataclass_fields__:
            if k == "_wm_image" or k not in d:
                continue
            v = d[k]
            if k in ("anchor", "text_anchor", "image_anchor"):
                try:
                    v = Anchor[v]
                except KeyError:
                    v = Anchor.BOTTOM_RIGHT
            elif isinstance(v, list):
                v = tuple(v)
            kwargs[k] = v
        return cls(**kwargs)


class WatermarkApplier:
    """把水印配置应用到目标图像，支持同时渲染文本+图片水印"""

    @staticmethod
    def _to_rgba(image: Image.Image) -> Image.Image:
        if image.mode == "RGBA":
            return image
        if image.mode in ("RGB", "L", "P"):
            return image.convert("RGBA")
        return image.convert("RGBA")

    @staticmethod
    def _font(size: int, path: Optional[str]) -> ImageFont.ImageFont:
        try:
            if path and os.path.exists(path):
                return ImageFont.truetype(path, size)
        except Exception:
            pass
        for candidate in [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]:
            if os.path.exists(candidate):
                try:
                    return ImageFont.truetype(candidate, size)
                except Exception:
                    continue
        return ImageFont.load_default()

    @classmethod
    def apply(cls, base: Image.Image, cfg: WatermarkConfig) -> Image.Image:
        rgba = cls._to_rgba(base)
        w, h = rgba.size
        short = min(w, h)

        if not cfg.text_enabled and not cfg.image_enabled:
            return base.copy()

        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        if cfg.combined_enabled and cfg.text_enabled and cfg.image_enabled:
            # 组合模式：文本+图片捆绑为一个整体
            combined = cls._render_combined(cfg, short)
            if combined is not None:
                if cfg.combined_rotation:
                    combined = combined.rotate(cfg.combined_rotation, expand=True, resample=Image.BICUBIC)
                x, y = cls._position(combined.size, (w, h), cfg.anchor,
                                     cfg.custom_x, cfg.custom_y, cfg.margin)
                layer.paste(combined, (int(x), int(y)), combined)
        else:
            # 独立模式或单水印模式
            if cfg.image_enabled:
                wm = cls._render_image(cfg, short)
                if wm is not None:
                    wm = cls._transform(wm, cfg.image_rotation, cfg.image_opacity)
                    if cfg.combined_enabled or (not cfg.combined_enabled and not cfg.text_enabled):
                        # 组合模式仅图片启用 或 独立模式
                        x, y = cls._position(wm.size, (w, h), cfg.anchor,
                                             cfg.custom_x, cfg.custom_y, cfg.margin)
                    else:
                        # 独立模式，使用图片自己的定位
                        x, y = cls._position(wm.size, (w, h), cfg.image_anchor,
                                             cfg.image_custom_x, cfg.image_custom_y, cfg.image_margin)
                    layer.paste(wm, (int(x), int(y)), wm)

            if cfg.text_enabled:
                wm = cls._render_text(cfg, short)
                if wm is not None:
                    wm = cls._transform(wm, cfg.text_rotation, cfg.text_opacity)
                    if cfg.combined_enabled or (not cfg.combined_enabled and not cfg.image_enabled):
                        x, y = cls._position(wm.size, (w, h), cfg.anchor,
                                             cfg.custom_x, cfg.custom_y, cfg.margin)
                    else:
                        x, y = cls._position(wm.size, (w, h), cfg.text_anchor,
                                             cfg.text_custom_x, cfg.text_custom_y, cfg.text_margin)
                    layer.paste(wm, (int(x), int(y)), wm)

        return Image.alpha_composite(rgba, layer)

    # ---------- 组合渲染 ----------
    @classmethod
    def _render_combined(cls, cfg: WatermarkConfig, short: int) -> Optional[Image.Image]:
        """把文本和图片渲染成一个组合水印"""
        img_wm = cls._render_image(cfg, short) if cfg.image_enabled else None
        txt_wm = cls._render_text(cfg, short) if cfg.text_enabled else None

        if img_wm is None and txt_wm is None:
            return None

        gap_px = int(short * cfg.combined_gap)

        # 组合模式 = 图文合成一体：各自只应用透明度，不应用各自旋转。
        # 整体朝向统一由 combined_rotation 控制，避免内部错位/歪斜。
        if img_wm is not None:
            img_wm = cls._transform(img_wm, 0.0, cfg.image_opacity)
        if txt_wm is not None:
            txt_wm = cls._transform(txt_wm, 0.0, cfg.text_opacity)

        if cfg.combined_layout == "vertical":
            # 上下布局
            total_h = 0
            max_w = 0
            if img_wm is not None:
                total_h += img_wm.height
                max_w = max(max_w, img_wm.width)
            if txt_wm is not None:
                total_h += txt_wm.height
                max_w = max(max_w, txt_wm.width)
            if img_wm is not None and txt_wm is not None:
                total_h += gap_px

            canvas = Image.new("RGBA", (max_w, total_h), (0, 0, 0, 0))
            y = 0
            if img_wm is not None:
                canvas.paste(img_wm, ((max_w - img_wm.width) // 2, y), img_wm)
                y += img_wm.height + gap_px
            if txt_wm is not None:
                canvas.paste(txt_wm, ((max_w - txt_wm.width) // 2, y), txt_wm)
        else:
            # 左右布局（默认）
            total_w = 0
            max_h = 0
            if img_wm is not None:
                total_w += img_wm.width
                max_h = max(max_h, img_wm.height)
            if txt_wm is not None:
                total_w += txt_wm.width
                max_h = max(max_h, txt_wm.height)
            if img_wm is not None and txt_wm is not None:
                total_w += gap_px

            canvas = Image.new("RGBA", (total_w, max_h), (0, 0, 0, 0))
            x = 0
            if img_wm is not None:
                canvas.paste(img_wm, (x, (max_h - img_wm.height) // 2), img_wm)
                x += img_wm.width + gap_px
            if txt_wm is not None:
                canvas.paste(txt_wm, (x, (max_h - txt_wm.height) // 2), txt_wm)

        return canvas

    # ---------- 通用变换（旋转+透明度） ----------
    @staticmethod
    def _transform(wm: Image.Image, rotation: float, opacity: float) -> Image.Image:
        if rotation:
            wm = wm.rotate(rotation, expand=True, resample=Image.BICUBIC)
        if opacity < 1.0:
            alpha = wm.split()[-1].point(lambda v: int(v * opacity))
            wm = Image.merge("RGBA", (*wm.split()[:3], alpha))
        return wm

    # ---------- 文本渲染 ----------
    @classmethod
    def _render_text(cls, cfg: WatermarkConfig, short: int) -> Optional[Image.Image]:
        if not cfg.text:
            return None
        font_size = max(8, int(short * cfg.text_scale))
        font = cls._font(font_size, cfg.text_font_path)

        bbox = None
        tw, th = 0, 0
        try:
            tmp = Image.new("RGBA", (1, 1))
            draw = ImageDraw.Draw(tmp)
            sw = cfg.text_stroke_width if cfg.text_stroke else 0
            bbox = draw.textbbox((0, 0), cfg.text, font=font, stroke_width=sw)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        except Exception:
            tw, th = font_size * len(cfg.text), int(font_size * 1.2)

        pad = 6
        canvas = Image.new(
            "RGBA", (max(1, tw + pad * 2), max(1, th + pad * 2)), (0, 0, 0, 0)
        )
        d = ImageDraw.Draw(canvas)
        if bbox:
            x, y = pad - bbox[0], pad - bbox[1]
        else:
            x, y = pad, pad
        sw = cfg.text_stroke_width if cfg.text_stroke else 0
        sf = cfg.text_stroke_color if cfg.text_stroke else None
        d.text((x, y), cfg.text, font=font, fill=cfg.text_color,
               stroke_width=sw, stroke_fill=sf)
        return canvas

    # ---------- 图片水印 ----------
    @classmethod
    def _render_image(cls, cfg: WatermarkConfig, short: int) -> Optional[Image.Image]:
        if cfg._wm_image is None and cfg.image_path:
            try:
                cfg._wm_image = Image.open(cfg.image_path).convert("RGBA")
            except Exception:
                return None
        if cfg._wm_image is None:
            return None
        wm = cfg._wm_image
        target_w = max(8, int(short * cfg.image_scale))
        ratio = target_w / wm.width
        new_size = (target_w, max(1, int(wm.height * ratio)))
        out = wm.resize(new_size, Image.LANCZOS)
        out = cls._apply_shape(out, getattr(cfg, "image_shape", "original"))
        return out

    # ---------- 形状裁切 ----------
    @staticmethod
    def _apply_shape(img: Image.Image, shape: str) -> Image.Image:
        """把 RGBA 水印图按所选形状裁切/遮罩。

        支持: original(原图) | square(正方形) | circle(圆形) | rounded(圆角方形)
        square/circle/rounded 均以短边为准居中裁切。
        遮罩用 4x 超采样绘制后缩小，保证边缘平滑。
        """
        if not shape or shape == "original":
            return img
        img = img.convert("RGBA")
        w, h = img.size
        s = min(w, h)
        left, top = (w - s) // 2, (h - s) // 2
        sq = img.crop((left, top, left + s, top + s))

        if shape == "square":
            return sq
        if shape not in ("circle", "rounded"):
            return img

        ss = 4  # 超采样倍数
        mask = Image.new("L", (s * ss, s * ss), 0)
        d = ImageDraw.Draw(mask)
        if shape == "circle":
            d.ellipse((0, 0, s * ss - 1, s * ss - 1), fill=255)
        else:  # rounded
            r = max(8 * ss, int(s * ss * 0.18))
            d.rounded_rectangle((0, 0, s * ss - 1, s * ss - 1), radius=r, fill=255)
        mask = mask.resize((s, s), Image.LANCZOS)
        sq.putalpha(mask)
        return sq

    # ---------- 位置计算 ----------
    @staticmethod
    def _position(wm_size, base_size, anchor: Anchor,
                  custom_x: float, custom_y: float, margin: float) -> Tuple[float, float]:
        ww, wh = wm_size
        bw, bh = base_size
        mx = int(min(bw, bh) * margin)
        my = mx
        a = anchor
        if a == Anchor.CUSTOM:
            return bw * custom_x - ww / 2, bh * custom_y - wh / 2
        if a in (Anchor.TOP_LEFT, Anchor.MID_LEFT, Anchor.BOTTOM_LEFT):
            x = mx
        elif a in (Anchor.TOP_CENTER, Anchor.CENTER, Anchor.BOTTOM_CENTER):
            x = (bw - ww) / 2
        else:
            x = bw - ww - mx
        if a in (Anchor.TOP_LEFT, Anchor.TOP_CENTER, Anchor.TOP_RIGHT):
            y = my
        elif a in (Anchor.MID_LEFT, Anchor.CENTER, Anchor.MID_RIGHT):
            y = (bh - wh) / 2
        else:
            y = bh - wh - my
        return x, y
