# -*- coding: utf-8 -*-
"""
HanZi Reference Plugin - Preferences and Configuration
"""

from __future__ import annotations
from dataclasses import dataclass
from GlyphsApp import Glyphs

PREF_PREFIX = "com.frankleng.Hanzi."

@dataclass
class Config:
    font_name: str = "STSongti-SC-Bold"
    fallback_font: str = "PingFangSC-Regular"
    color_r: float = 0.0
    color_g: float = 0.48
    color_b: float = 1.0
    opacity: float = 0.25
    offset_x: float = 0.0
    offset_y: float = 0.0
    scale: float = 1.0
    rotation: float = 0.0
    show_all_layers: bool = True

def get_default_config() -> Config:
    return Config()

def load_config() -> Config:
    cfg = Config()
    defaults = Glyphs.defaults
    
    def _get(key, default_val, cast_type):
        val = defaults[PREF_PREFIX + key]
        if val is None:
            return default_val
        try:
            return cast_type(val)
        except (ValueError, TypeError):
            return default_val

    cfg.font_name = _get("font_name", cfg.font_name, str)
    cfg.fallback_font = _get("fallback_font", cfg.fallback_font, str)
    cfg.color_r = _get("color_r", cfg.color_r, float)
    cfg.color_g = _get("color_g", cfg.color_g, float)
    cfg.color_b = _get("color_b", cfg.color_b, float)
    cfg.opacity = _get("opacity", cfg.opacity, float)
    cfg.offset_x = _get("offset_x", cfg.offset_x, float)
    cfg.offset_y = _get("offset_y", cfg.offset_y, float)
    cfg.scale = _get("scale", cfg.scale, float)
    cfg.rotation = _get("rotation", cfg.rotation, float)
    cfg.show_all_layers = _get("show_all_layers", cfg.show_all_layers, bool)
    return cfg

def save_config_value(key: str, value: any) -> None:
    Glyphs.defaults[PREF_PREFIX + key] = value