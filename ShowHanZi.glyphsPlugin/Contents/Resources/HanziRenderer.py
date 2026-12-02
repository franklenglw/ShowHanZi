# -*- coding: utf-8 -*-
"""
HanZi Reference Plugin - Canvas Renderer
"""

from __future__ import annotations
import traceback
import objc
from AppKit import (
    NSGraphicsContext, NSColor, NSFont, NSString, 
    NSFontAttributeName, NSForegroundColorAttributeName, NSAffineTransform
)
from Foundation import NSDictionary
from GlyphsApp import Glyphs
from GlyphsApp.plugins import ReporterPlugin
import HanziPreferences as prefs


class HanziRenderer(ReporterPlugin):
    
    @objc.python_method
    def settings(self) -> None:
        self.menuName = Glyphs.localize({
            'en': 'HanZi Reference',
            'zh': '参考汉字'
        })
        self.cfg = prefs.load_config()

    @objc.python_method
    def _get_ns_font(self, size: float):
        for name in (self.cfg.font_name, self.cfg.fallback_font):
            if not name:
                continue
            for test_name in (name, name.replace("-", " ")):
                font = NSFont.fontWithName_size_(test_name, size)
                if font:
                    return font
        return None

    @objc.python_method
    def foreground(self, layer) -> None:
        self._render(layer)

    @objc.python_method
    def inactiveLayerForeground(self, layer) -> None:
        if self.cfg.show_all_layers:
            self._render(layer)

    @objc.python_method
    def _render(self, layer) -> None:
        try:
            self.cfg = prefs.load_config()
            if not self.cfg.font_name and not self.cfg.fallback_font:
                return

            glyph = layer.parent
            if glyph is None:
                return

            uni_int = glyph.unicodeChar()
            if not uni_int and "." in glyph.name:
                base_name = glyph.name.split(".")[0]
                uni_int = Glyphs.glyphInfoForName(base_name).unicodeChar()

            if not uni_int:
                return

            upm = float(glyph.parent.upm)
            ns_font = self._get_ns_font(upm)
            if not ns_font:
                return

            self._draw_glyph(ns_font, uni_int, layer, upm)

        except Exception:
            traceback.print_exc()

    @objc.python_method
    def _draw_glyph(self, ns_font, uni_int, layer, upm):
        char_str = NSString.stringWithString_(chr(uni_int))
        color = NSColor.colorWithCalibratedRed_green_blue_alpha_(
            self.cfg.color_r, self.cfg.color_g, self.cfg.color_b, self.cfg.opacity
        )
        
        attrs = NSDictionary.dictionaryWithObjects_forKeys_(
            [ns_font, color],
            [NSFontAttributeName, NSForegroundColorAttributeName]
        )

        rect = char_str.boundingRectWithSize_options_attributes_((10000, 10000), 1, attrs)
        text_center_y = rect.origin.y + rect.size.height / 2.0

        target_width = float(layer.width or 0)
        text_width = float(char_str.sizeWithAttributes_(attrs).width)

        baseline_y = upm / 2.0
        try:
            baseline_y = (abs(float(layer.master.ascender)) + abs(float(layer.master.descender))) / 2.0
        except Exception:
            pass
        
        base_dx = (target_width - text_width) / 2.0 + self.cfg.offset_x
        base_dy = (baseline_y - text_center_y) + self.cfg.offset_y

        box_cx = target_width / 2.0
        box_cy = upm * 0.3
        try:
            box_cy = (float(layer.master.ascender) + float(layer.master.descender)) / 2.0
        except Exception:
            pass

        local_cx = box_cx - base_dx
        local_cy = box_cy - base_dy

        NSGraphicsContext.saveGraphicsState()
        try:
            transform = NSAffineTransform.transform()
            transform.translateXBy_yBy_(base_dx, base_dy)
            transform.translateXBy_yBy_(local_cx, local_cy)
            
            if self.cfg.rotation != 0.0:
                transform.rotateByDegrees_(self.cfg.rotation)
            if self.cfg.scale != 1.0:
                transform.scaleBy_(self.cfg.scale)
                
            transform.translateXBy_yBy_(-local_cx, -local_cy)
            transform.concat()

            char_str.drawAtPoint_withAttributes_((0, 0), attrs)
        finally:
            NSGraphicsContext.restoreGraphicsState()