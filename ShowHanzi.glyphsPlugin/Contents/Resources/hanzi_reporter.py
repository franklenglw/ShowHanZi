"""
Show Hanzi Reporter: A Glyphs plugin to display system fonts as reference glyphs.

Based on AZ Shadow by Hugo Jourdan (https://github.com/azerty-typefaces/AZ-Shadow)
and ReferenceGlyph by Morisawa Inc. (https://github.com/morisawa-inc/ReferenceGlyph)
Licensed under the Apache License 2.0.
"""

from __future__ import annotations
import traceback
import math
from typing import Any
import objc
import hanzi_core as core
from AppKit import (
    NSGraphicsContext, NSColor, NSFont, NSString, NSFontAttributeName,
    NSForegroundColorAttributeName, NSAffineTransform
)
from Foundation import NSDictionary
from GlyphsApp import Glyphs
from GlyphsApp.plugins import ReporterPlugin


class ShowHanzi(ReporterPlugin):
    @objc.python_method
    def settings(self) -> None:
        self.menuName = Glyphs.localize({
            'en': 'Reference HanZi',
            'zh': '参考汉字'
        })
        self.shadowPrefs = core.prefs()

    @objc.python_method
    def _resolve_font(self, prefs: Any, size: float):
        """按优先级解析字体：首选 → 备用 → 名称去连字符 → None。"""
        candidates = [prefs.font_name, prefs.fallback_font_name]
        for name in candidates:
            if not name:
                continue
            font = NSFont.fontWithName_size_(name, size)
            if font:
                return font
            font = NSFont.fontWithName_size_(name.replace("-", " "), size)
            if font:
                return font
        return None

    @objc.python_method
    def foreground(self, layer: Any) -> None:
        if not self._is_text_tool_active(layer):
            self._draw(layer)

    @objc.python_method
    def inactiveLayerForeground(self, layer: Any) -> None:
        if not self._is_text_tool_active(layer) and self.shadowPrefs.scope == "all":
            self._draw(layer)

    @objc.python_method
    def _get_current_tool(self, layer: Any) -> Any:
        """获取当前激活的编辑工具"""
        try:
            tool = layer.parent.parent.parent.windowController().toolEventDelegate()
            if tool.respondsToSelector_("currentTool"):
                return tool.currentTool()
            return tool
        except Exception:
            return None

    @objc.python_method
    def _is_text_tool_active(self, layer: Any) -> bool:
        try:
            tool = self._get_current_tool(layer)
            if tool is None:
                return False
            return str(tool.className()).startswith("GlyphsToolText")
        except Exception:
            return False

    @objc.python_method
    def _edit_box_center(self, layer: Any, upm: float) -> tuple:
        """
        编辑框（字身框）的【几何中心】。

        - 水平：0 ~ 该字形的字宽(advance width) 的中点，即 字宽 / 2。
        - 垂直：descender ~ ascender 的中点，即 (ascender + descender) / 2。
          descender 是负数，必须直接相加后再除以 2，不能用绝对值相加。
        """
        cx = float(layer.width or 0) / 2.0
        cy = upm * 0.3
        try:
            master = layer.master
            ascender = float(master.ascender)
            descender = float(master.descender)
            cy = (ascender + descender) / 2.0
        except Exception:
            pass
        return cx, cy

    @objc.python_method
    def _placement_center_y(self, layer: Any, upm: float) -> float:
        """
        参考字“默认摆放”时的垂直锚点。
        保持旧版的 (|ascender| + |descender|) / 2 以确保默认位置不变。
        """
        cy = upm / 2.0
        try:
            master = layer.master
            ascender = float(master.ascender)
            descender = float(master.descender)
            cy = (abs(ascender) + abs(descender)) / 2.0
        except Exception:
            pass
        return cy

    @objc.python_method
    def _draw(self, layer: Any) -> None:
        try:
            prefs = self.shadowPrefs
            if not prefs.font_name and not prefs.fallback_font_name:
                return

            glyph = layer.parent
            if glyph is None:
                return

            unicode_int = glyph.unicodeChar()
            if not unicode_int:
                if "." in glyph.name:
                    nameWithoutSuffix = glyph.name[:glyph.name.find(".")]
                    unicode_int = Glyphs.glyphInfoForName(nameWithoutSuffix).unicodeChar()

            if not unicode_int:
                return

            upm = float(glyph.parent.upm)
            font = self._resolve_font(prefs, upm)
            if not font:
                return

            self._draw_system_text(font, unicode_int, upm, prefs, layer)

        except Exception:
            traceback.print_exc()

    @objc.python_method
    def _draw_system_text(self, font: Any, unicode_int: int, upm: float, prefs: Any, layer: Any) -> None:
        char_str = chr(unicode_int)
        ns_str = NSString.stringWithString_(char_str)

        r, g, b = prefs.color
        color = NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, prefs.alpha_scale)

        draw_attrs = NSDictionary.dictionaryWithObjects_forKeys_(
            [font, color],
            [NSFontAttributeName, NSForegroundColorAttributeName]
        )

        # 参考字排版框（相对文本绘制原点）的竖直中心，用于默认摆放。
        bounding_rect = ns_str.boundingRectWithSize_options_attributes_(
            (10000, 10000), 1, draw_attrs
        )
        vcy = bounding_rect.origin.y + bounding_rect.size.height / 2.0

        target_advance = float(layer.width or 0)
        ref_advance = float(ns_str.sizeWithAttributes_(draw_attrs).width)

        # ---------- 默认摆放（无旋转/缩放时的位置，保持原有行为不变）----------
        place_y = self._placement_center_y(layer, upm)
        final_dx = (target_advance / 2.0 - ref_advance / 2.0) + prefs.offset_x
        final_dy = (place_y - vcy) + prefs.offset_y

        # ---------- 旋转/缩放的基准点 = 编辑框（字身框）的几何中心 ----------
        # 移除了以 Glyphs 旋转工具锚点为中心的冲突逻辑，强制锁定在 box_cy
        box_cx, box_cy = self._edit_box_center(layer, upm)
        cx, cy = box_cx, box_cy

        # 基准点最终要落在编辑框中心，因此它在“本地（绘制）坐标”中的位置
        # = 目标中心 − 默认摆放偏移。这样旋转/缩放始终绕编辑框中心进行。
        local_cx = cx - final_dx
        local_cy = cy - final_dy

        NSGraphicsContext.saveGraphicsState()
        try:
            transform = NSAffineTransform.transform()

            # 1) 最外层：整体平移到默认位置（含用户偏移），不旋转时与原来完全一致
            transform.translateXBy_yBy_(final_dx, final_dy)
            # 2) 把旋转基准点移到坐标原点
            transform.translateXBy_yBy_(local_cx, local_cy)
            # 3) 旋转
            if prefs.rotate != 0.0:
                transform.rotateByDegrees_(prefs.rotate)
            # 4) 缩放
            if prefs.scale != 1.0:
                transform.scaleBy_(prefs.scale)
            # 5) 最先作用到点上：从基准点相对坐标还原
            transform.translateXBy_yBy_(-local_cx, -local_cy)

            transform.concat()

            # 在原点绘制文本，所有变换由矩阵统一处理
            ns_str.drawAtPoint_withAttributes_((0, 0), draw_attrs)
        finally:
            NSGraphicsContext.restoreGraphicsState()