# -*- coding: utf-8 -*-
"""
HanZi Reference Plugin - User Interface Panel
"""

from __future__ import annotations
import traceback
import objc
from AppKit import (
    NSColor, NSColorSpace, NSColorWell, NSControlSizeSmall, NSFont, 
    NSMakeRect, NSView, NSViewWidthSizable, NSViewMinXMargin, NSViewMaxXMargin, 
    NSPopUpButton, NSFontManager, NSSlider, NSTextField, NSButton, NSBezelStyleRounded
)
from GlyphsApp import Glyphs
from GlyphsApp.plugins import PalettePlugin
import HanziPreferences as prefs


class HanziInterface(PalettePlugin):

    @objc.python_method
    def settings(self) -> None:
        self.name = Glyphs.localize({'en': 'Show HanZi Reference', 'zh': '显示参考汉字'})
        
        # 本地化字典
        self.loc = {
            'select_font': Glyphs.localize({'en': '-- Select Font --', 'zh': '-- 选择字体 --'}),
            'reset_font': Glyphs.localize({'en': 'Reset Font', 'zh': '重设字体'}),
            'reset_transform': Glyphs.localize({'en': 'Reset Transform', 'zh': '重设变换'}),
            'scale': Glyphs.localize({'en': 'Scale', 'zh': '缩放'}),
            'rotate': Glyphs.localize({'en': 'Rotate', 'zh': '旋转'}),
            'x': 'X',
            'y': 'Y'
        }
        
        # 精准计算面板总高度：上下边距 + 7行控件 + 6个间隙
        # PAD_Y = 6, ROW_H = 20, GAP = 4
        height = 6 * 2 + 20 * 7 + 4 * 6  # 结果是 176
        
        self._view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 220, height))
        self._view.setAutoresizingMask_(NSViewWidthSizable)
        
        self._font_map = {}
        self._build_ui()
        
        self.dialog = self._view
        self.min = height
        self.max = height
        
        self._refresh_ui()

    @objc.python_method
    def _build_ui(self):
        PAD_X = 10.0
        GAP = 4.0
        ROW_H = 20.0
        
        # 从顶部往下排，第一行控件在总高度减去顶部边距和行高后开始
        y = self._view.frame().size.height - 6.0 - ROW_H
        
        # 1. 字体选择
        self.font_popup = NSPopUpButton.alloc().initWithFrame_(NSMakeRect(PAD_X, y, 200, ROW_H))
        self.font_popup.setControlSize_(NSControlSizeSmall)
        self.font_popup.setAutoresizingMask_(NSViewWidthSizable)
        self.font_popup.setTarget_(self)
        self.font_popup.setAction_("fontSelected:")
        self._view.addSubview_(self.font_popup)
        y -= (ROW_H + GAP)
        
        # 2. 颜色与透明度
        self.color_well = NSColorWell.alloc().initWithFrame_(NSMakeRect(PAD_X, y, 40, ROW_H))
        self.color_well.setTarget_(self)
        self.color_well.setAction_("colorChanged:")
        self._view.addSubview_(self.color_well)
        
        self.opacity_slider = NSSlider.alloc().initWithFrame_(NSMakeRect(PAD_X + 40 + GAP, y, 200 - 40 - GAP, ROW_H))
        self.opacity_slider.setMinValue_(0.0)
        self.opacity_slider.setMaxValue_(1.0)
        self.opacity_slider.setControlSize_(NSControlSizeSmall)
        self.opacity_slider.setAutoresizingMask_(NSViewWidthSizable)
        self.opacity_slider.setTarget_(self)
        self.opacity_slider.setAction_("opacityChanged:")
        self._view.addSubview_(self.opacity_slider)
        y -= (ROW_H + GAP)
        
        # 3. 缩放
        self.scale_val, self.scale_slider = self._make_slider_row(y, self.loc['scale'], 0, 200, "scaleChanged:")
        y -= (ROW_H + GAP)
        
        # 4. 旋转
        self.rot_val, self.rot_slider = self._make_slider_row(y, self.loc['rotate'], -180, 180, "rotateChanged:")
        y -= (ROW_H + GAP)
        
        # 5. X 偏移
        self.x_val, self.x_slider = self._make_slider_row(y, self.loc['x'], -999, 999, "xChanged:")
        y -= (ROW_H + GAP)
        
        # 6. Y 偏移
        self.y_val, self.y_slider = self._make_slider_row(y, self.loc['y'], -999, 999, "yChanged:")
        y -= (ROW_H + GAP)
        
        # 7. 按钮组
        btn_w = (200 - GAP) / 2.0
        
        self.btn_reset_font = NSButton.alloc().initWithFrame_(NSMakeRect(PAD_X, y, btn_w, ROW_H))
        self.btn_reset_font.setTitle_(self.loc['reset_font'])
        self.btn_reset_font.setBezelStyle_(NSBezelStyleRounded)
        self.btn_reset_font.setControlSize_(NSControlSizeSmall)
        self.btn_reset_font.setAutoresizingMask_(NSViewWidthSizable | NSViewMaxXMargin)
        self.btn_reset_font.setTarget_(self)
        self.btn_reset_font.setAction_("resetFont:")
        self._view.addSubview_(self.btn_reset_font)
        
        self.btn_reset_trans = NSButton.alloc().initWithFrame_(NSMakeRect(PAD_X + btn_w + GAP, y, btn_w, ROW_H))
        self.btn_reset_trans.setTitle_(self.loc['reset_transform'])
        self.btn_reset_trans.setBezelStyle_(NSBezelStyleRounded)
        self.btn_reset_trans.setControlSize_(NSControlSizeSmall)
        self.btn_reset_trans.setAutoresizingMask_(NSViewWidthSizable | NSViewMinXMargin)
        self.btn_reset_trans.setTarget_(self)
        self.btn_reset_trans.setAction_("resetTransform:")
        self._view.addSubview_(self.btn_reset_trans)

    @objc.python_method
    def _make_slider_row(self, y, label, min_v, max_v, action):
        PAD_X = 10.0
        
        lbl = NSTextField.alloc().initWithFrame_(NSMakeRect(PAD_X, y, 40, 20))
        lbl.setStringValue_(label)
        lbl.setBezeled_(False)
        lbl.setDrawsBackground_(False)
        lbl.setEditable_(False)
        lbl.setFont_(NSFont.systemFontOfSize_(11))
        self._view.addSubview_(lbl)
        
        val = NSTextField.alloc().initWithFrame_(NSMakeRect(PAD_X + 40, y, 45, 20))
        val.setControlSize_(NSControlSizeSmall)
        val.setEditable_(False)
        val.setBezeled_(True)
        self._view.addSubview_(val)
        
        slider = NSSlider.alloc().initWithFrame_(NSMakeRect(PAD_X + 90, y, 200 - 90, 20))
        slider.setMinValue_(min_v)
        slider.setMaxValue_(max_v)
        slider.setControlSize_(NSControlSizeSmall)
        slider.setAutoresizingMask_(NSViewWidthSizable)
        slider.setTarget_(self)
        slider.setAction_(action)
        self._view.addSubview_(slider)
        
        return val, slider

    @objc.python_method
    def _populate_fonts(self):
        fm = NSFontManager.sharedFontManager()
        families = sorted(fm.availableFontFamilies())
        
        self.font_popup.removeAllItems()
        self.font_popup.addItemWithTitle_(self.loc['select_font'])
        self._font_map = {}
        
        for fam in families:
            display_name = fam
            try:
                if hasattr(fm, "localizedNameForFamily_face_"):
                    loc = fm.localizedNameForFamily_face_(fam, None)
                    if loc: display_name = str(loc)
            except Exception:
                pass
                
            title = display_name
            if title in self._font_map:
                title = f"{display_name} ({fam})"
                
            self._font_map[title] = fam
            self.font_popup.addItemWithTitle_(title)

    @objc.python_method
    def _refresh_ui(self):
        cfg = prefs.load_config()
        
        if self.font_popup.numberOfItems() == 0:
            self._populate_fonts()
            
        found_idx = 0
        for i, title in enumerate(self._font_map.keys()):
            if self._font_map[title] == cfg.font_name:
                found_idx = i + 1
                break
        self.font_popup.selectItemAtIndex_(found_idx)
        
        self.color_well.setColor_(NSColor.colorWithCalibratedRed_green_blue_alpha_(
            cfg.color_r, cfg.color_g, cfg.color_b, 1.0
        ))
        self.opacity_slider.setDoubleValue_(cfg.opacity)
        
        self.scale_slider.setDoubleValue_(cfg.scale * 100)
        self.scale_val.setStringValue_(f"{cfg.scale * 100:.0f}%")
        
        self.rot_slider.setDoubleValue_(cfg.rotation)
        self.rot_val.setStringValue_(f"{cfg.rotation:.0f}°")
        
        self.x_slider.setDoubleValue_(cfg.offset_x)
        self.x_val.setStringValue_(f"{cfg.offset_x:.0f}")
        
        self.y_slider.setDoubleValue_(cfg.offset_y)
        self.y_val.setStringValue_(f"{cfg.offset_y:.0f}")

    @objc.python_method
    def _trigger_update(self):
        Glyphs.redraw()
        self._refresh_ui()

    def fontSelected_(self, sender):
        title = sender.titleOfSelectedItem()
        if title and title in self._font_map:
            prefs.save_config_value("font_name", self._font_map[title])
        else:
            prefs.save_config_value("font_name", "")
        self._trigger_update()

    def colorChanged_(self, sender):
        c = sender.color().colorUsingColorSpace_(NSColorSpace.deviceRGBColorSpace())
        if c:
            prefs.save_config_value("color_r", float(c.redComponent()))
            prefs.save_config_value("color_g", float(c.greenComponent()))
            prefs.save_config_value("color_b", float(c.blueComponent()))
            self._trigger_update()

    def opacityChanged_(self, sender):
        prefs.save_config_value("opacity", float(sender.doubleValue()))
        self._trigger_update()

    def scaleChanged_(self, sender):
        prefs.save_config_value("scale", float(sender.doubleValue()) / 100.0)
        self._trigger_update()

    def rotateChanged_(self, sender):
        prefs.save_config_value("rotation", float(sender.doubleValue()))
        self._trigger_update()

    def xChanged_(self, sender):
        prefs.save_config_value("offset_x", float(sender.doubleValue()))
        self._trigger_update()

    def yChanged_(self, sender):
        prefs.save_config_value("offset_y", float(sender.doubleValue()))
        self._trigger_update()

    def resetFont_(self, sender):
        defaults = prefs.get_default_config()
        prefs.save_config_value("font_name", defaults.font_name)
        prefs.save_config_value("fallback_font", defaults.fallback_font)
        prefs.save_config_value("color_r", defaults.color_r)
        prefs.save_config_value("color_g", defaults.color_g)
        prefs.save_config_value("color_b", defaults.color_b)
        prefs.save_config_value("opacity", defaults.opacity)
        self._trigger_update()

    def resetTransform_(self, sender):
        defaults = prefs.get_default_config()
        prefs.save_config_value("offset_x", defaults.offset_x)
        prefs.save_config_value("offset_y", defaults.offset_y)
        prefs.save_config_value("scale", defaults.scale)
        prefs.save_config_value("rotation", defaults.rotation)
        self._trigger_update()