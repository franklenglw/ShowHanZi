"""
Show Hanzi's core logic without AppKit.
Based on AZ Shadow by Hugo Jourdan (https://github.com/azerty-typefaces/AZ-Shadow)
and ReferenceGlyph by Morisawa Inc. (https://github.com/morisawa-inc/ReferenceGlyph)
Licensed under the Apache License 2.0.
"""

from __future__ import annotations
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache
from typing import TypeVar
from GlyphsApp import Glyphs

PREF = "com.frankleng.ShowHanzi."
DEFAULT_RGB = (0.0, 0.48, 1.0)

T = TypeVar("T")

@dataclass
class Prefs:
    glyph: str = "H"
    font_name: str = "STSongti-SC-Bold"
    fallback_font_name: str = "PingFangSC-Regular"
    color: tuple[float, float, float] = DEFAULT_RGB
    alpha_scale: float = 0.25
    offset_x: float = 0.0
    offset_y: float = 0.0
    scale: float = 1.0
    rotate: float = 0.0
    width_diff: bool = False
    scope: str = "all"

def as_glyph(value: object) -> str | None:
    if not isinstance(value, str): return None
    return str(value).strip() or None

def as_font_name(value: object) -> str | None:
    if not isinstance(value, str): return None
    return str(value).strip() or None

def as_alpha_scale(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)): return None
    return max(0.0, min(1.0, float(value)))

def as_color(value: object) -> tuple[float, float, float] | None:
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable): return None
    try:
        parts = [max(0.0, min(1.0, float(c))) for c in value]
    except (TypeError, ValueError): return None
    return (parts[0], parts[1], parts[2]) if len(parts) >= 3 else None

def as_bool(value: object) -> bool | None:
    if isinstance(value, bool): return value
    return bool(value) if isinstance(value, int) and value in (0, 1) else None

def as_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)): return None
    return float(value)

def as_scope(value: object) -> str | None:
    if not isinstance(value, str): return None
    return str(value).strip()

VALIDATORS: dict[str, Callable[[object], object]] = {
    "glyph": as_glyph,
    "font_name": as_font_name,
    "fallback_font_name": as_font_name,
    "color": as_color,
    "alpha_scale": as_alpha_scale,
    "offset_x": as_float,
    "offset_y": as_float,
    "scale": as_float,
    "rotate": as_float,
    "width_diff": as_bool,
    "scope": as_scope,
}

# 用于分类重置
FONT_KEYS = ("font_name", "fallback_font_name", "color", "alpha_scale")
TRANSFORM_KEYS = ("offset_x", "offset_y", "scale", "rotate")

def _load(name: str, valid: Callable[[object], T | None], default: T) -> T:
    # 仅读取插件自身的偏好设置，不再读取 AZ Shadow 的数据
    key = PREF + name
    value = valid(Glyphs.defaults[key])
    if value is not None: 
        return value
    return default

def load_prefs() -> Prefs:
    default = Prefs()
    return Prefs(
        glyph=_load("glyph", as_glyph, default.glyph),
        font_name=_load("font_name", as_font_name, default.font_name),
        fallback_font_name=_load("fallback_font_name", as_font_name, default.fallback_font_name),
        color=_load("color", as_color, default.color),
        alpha_scale=_load("alpha_scale", as_alpha_scale, default.alpha_scale),
        offset_x=_load("offset_x", as_float, default.offset_x),
        offset_y=_load("offset_y", as_float, default.offset_y),
        scale=_load("scale", as_float, default.scale),
        rotate=_load("rotate", as_float, default.rotate),
        width_diff=_load("width_diff", as_bool, default.width_diff),
        scope=_load("scope", as_scope, default.scope),
    )

@cache
def prefs() -> Prefs:
    return load_prefs()

def save(prefs: Prefs, name: str, value: object) -> bool:
    valid = VALIDATORS[name](value)
    if valid is None: return False
    setattr(prefs, name, valid)
    Glyphs.defaults[PREF + name] = list(valid) if isinstance(valid, tuple) else valid
    return True

def reload(prefs: Prefs, name: str) -> bool:
    value = _load(name, VALIDATORS[name], getattr(Prefs(), name))
    if value == getattr(prefs, name): return False
    setattr(prefs, name, value)
    return True

class Focus:
    VERSION = 1
    def __init__(self, redraw: Callable[[], None] | None = None) -> None:
        self.font: object = None
        self.names: frozenset[str] = frozenset()
        self._redraw = redraw
    def focus(self, font: object, names: Iterable[str] | None) -> None:
        self.names = frozenset(str(name) for name in names) if names else frozenset()
        self.font = font if self.names else None
        if self._redraw is not None: self._redraw()
    def allows(self, font: object, name: str) -> bool:
        return not self.names or self.font != font or name in self.names

def reset_font(prefs_obj: Prefs) -> None:
    """仅重置字体相关设置：字体名、备用字体、颜色、透明度。"""
    default_prefs = Prefs()
    for name in FONT_KEYS:
        save(prefs_obj, name, getattr(default_prefs, name))

def reset_transform(prefs_obj: Prefs) -> None:
    """仅重置变换相关设置：X/Y 偏移、缩放、旋转。"""
    default_prefs = Prefs()
    for name in TRANSFORM_KEYS:
        save(prefs_obj, name, getattr(default_prefs, name))

def reset_all(prefs_obj: Prefs) -> None:
    """将所有的设置恢复到默认值（兜底）。"""
    reset_font(prefs_obj)
    reset_transform(prefs_obj)