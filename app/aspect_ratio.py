# -*- coding: utf-8 -*-
"""画面比例分类模块

根据图片宽高比将图片归类，便于在批量加水印时为不同比例的画面
设置各自的水印位置/参数（例如竖图把水印放到下中、横图放到右下）。

分类规则（基于宽高比 ratio = width / height）：
- 方图   (square)      : 0.92 <= ratio <= 1.08
- 横图   (landscape)   : ratio > 1.08 且 ratio < 2.0
- 宽屏/全景 (panorama)  : ratio >= 2.0
- 竖图   (portrait)    : ratio < 0.92 且 ratio > 0.5
- 长图   (portrait_long): ratio <= 0.5
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Tuple


class AspectCategory(Enum):
    """画面比例类别"""
    SQUARE = "方图"
    LANDSCAPE = "横图"
    PANORAMA = "宽屏"
    PORTRAIT = "竖图"
    PORTRAIT_LONG = "长图"

    @property
    def key(self) -> str:
        """用于配置分组的稳定键名（英文，不受显示名变化影响）"""
        return self.name.lower()


# 用于配置分组时遍历的稳定顺序
ALL_CATEGORIES: Tuple[AspectCategory, ...] = (
    AspectCategory.LANDSCAPE,
    AspectCategory.PORTRAIT,
    AspectCategory.SQUARE,
    AspectCategory.PANORAMA,
    AspectCategory.PORTRAIT_LONG,
)


@dataclass(frozen=True)
class AspectInfo:
    """一张图片的画面比例信息"""
    width: int
    height: int
    ratio: float            # width / height
    category: AspectCategory

    @property
    def label(self) -> str:
        """展示用标签，如 '横图 16:9'"""
        return f"{self.category.value} {self.width}:{self.height}"


def classify(width: int, height: int) -> AspectInfo:
    """根据宽高返回 AspectInfo"""
    if width <= 0 or height <= 0:
        return AspectInfo(width, height, 1.0, AspectCategory.SQUARE)
    ratio = width / height
    if 0.92 <= ratio <= 1.08:
        cat = AspectCategory.SQUARE
    elif ratio > 1.08:
        cat = AspectCategory.PANORAMA if ratio >= 2.0 else AspectCategory.LANDSCAPE
    else:  # ratio < 0.92
        cat = AspectCategory.PORTRAIT_LONG if ratio <= 0.5 else AspectCategory.PORTRAIT
    return AspectInfo(width, height, ratio, cat)


def simplify_ratio(width: int, height: int, max_den: int = 50) -> Tuple[int, int]:
    """把任意宽高近似化简成常见的比例（如 1920x1080 -> 16:9）。

    使用欧几里得算法求最大公约数，若化简后分母过大（说明不是常见比例），
    则在常见比例表中找最接近的一个返回。
    """
    common = [
        (1, 1), (4, 3), (3, 2), (16, 9), (16, 10), (21, 9),
        (3, 4), (2, 3), (9, 16), (10, 16), (9, 21),
        (2, 1), (1, 2), (3, 1), (1, 3),
    ]
    if width <= 0 or height <= 0:
        return (1, 1)
    # 先用 gcd 化简
    import math
    g = math.gcd(width, height)
    rw, rh = width // g, height // g
    if rh <= max_den and rw <= max_den:
        return (rw, rh)
    # 否则匹配常见比例
    target = width / height
    best = (1, 1)
    best_diff = 1e9
    for cw, ch in common:
        r = cw / ch
        diff = abs(r - target)
        if diff < best_diff:
            best_diff = diff
            best = (cw, ch)
    return best
