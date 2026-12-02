"""
Show Hanzi palette settings.

Based on AZ Shadow by Hugo Jourdan (https://github.com/azerty-typefaces/AZ-Shadow)
and ReferenceGlyph by Morisawa Inc. (https://github.com/morisawa-inc/ReferenceGlyph)
Licensed under the Apache License 2.0.
"""
from __future__ import annotations
import traceback
import objc
import hanzi_core as core
from AppKit import (
    NSColor, NSColorPanel, NSColorSpace, NSColorWell, NSControlSizeSmall,
    NSFont, NSMakeRect, NSView, NSViewWidthSizable, NSViewMinXMargin, NSViewMaxXMargin, NSPopUpButton, NSFontManager,
    NSSlider, NSTextField, NSButton, NSBezelStyleRounded, NSTextAlignmentCenter
)
from Foundation import NSNotificationCenter, NSUserDefaultsDidChangeNotification
from GlyphsApp import UPDATEINTERFACE, Glyphs
from GlyphsApp.plugins import PalettePlugin

PAD_X = 10.0
PAD_Y = 6.0
ROW_H = 20.0
GAP = 4.0
WIDTH = 220.0
HEIGHT = PAD_Y * 2 + ROW_H * 7 + GAP * 6
REPORTER_CLASS = "ShowHanzi"


class ShowHanziPalette(PalettePlugin):
    @objc.python_method
    def settings(self) -> None:
        self.name = Glyphs.localize({'en': 'Show Reference HanZi', 'zh': '显示参考汉字'})

        self._last_state = None
        # 字体显示名 -> 内部家族名 的映射
        self._font_display_to_name: dict[str, str] = {}

        # WIDTH 只是调色板首次打开时的默认宽度，用来保证所有控件默认完整显示。
        # 这里不设置任何“最小宽度”：侧边栏被拖窄时面板允许继续缩得更小（控件被裁切属正常现象）。
        # 面板宽度由下面的 autoresizing mask 决定，只跟随侧边栏伸缩，不给自己加宽度下限。
        view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, WIDTH, HEIGHT))
        view.setAutoresizingMask_(NSViewWidthSizable)
        self._view = view

        self.localized = {
            'label_x': Glyphs.localize({'en': 'X', 'zh': 'X'}),
            'label_y': Glyphs.localize({'en': 'Y', 'zh': 'Y'}),
            'label_s': Glyphs.localize({'en': 'Scale', 'zh': '缩放'}),
            'label_r': Glyphs.localize({'en': 'Rotate', 'zh': '旋转'}),
            'btn_reset_font': Glyphs.localize({'en': 'Reset Font', 'zh': '重设字体'}),
            'btn_reset_transform': Glyphs.localize({'en': 'Reset Transform', 'zh': '重设变换'}),
        }

        y_offset = HEIGHT - PAD_Y - ROW_H

        # 1. 字体下拉
        self.fontPopUp = NSPopUpButton.alloc().initWithFrame_(
            NSMakeRect(PAD_X, y_offset, WIDTH - (PAD_X * 2), ROW_H)
        )
        self.fontPopUp.setControlSize_(NSControlSizeSmall)
        self.fontPopUp.setAutoresizingMask_(NSViewWidthSizable)
        self.fontPopUp.setTarget_(self)
        self.fontPopUp.setAction_("hanziFontChanged:")
        self._view.addSubview_(self.fontPopUp)
        y_offset -= (ROW_H + GAP)

        # 2. 颜色 + 填充透明度 (0.0 - 1.0)
        self.colorWell = NSColorWell.alloc().initWithFrame_(NSMakeRect(PAD_X, y_offset, 40.0, ROW_H))
        self.colorWell.setTarget_(self)
        self.colorWell.setAction_("hanziColor:")
        self._view.addSubview_(self.colorWell)

        self.fillSlider = NSSlider.alloc().initWithFrame_(
            NSMakeRect(PAD_X + 40 + GAP, y_offset, WIDTH - (PAD_X * 2) - 40 - GAP, ROW_H)
        )
        self.fillSlider.setMinValue_(0.0)
        self.fillSlider.setMaxValue_(1.0)
        self.fillSlider.setControlSize_(NSControlSizeSmall)
        self.fillSlider.setAutoresizingMask_(NSViewWidthSizable)
        self.fillSlider.setTarget_(self)
        self.fillSlider.setAction_("hanziFillAlphaChanged:")
        self._view.addSubview_(self.fillSlider)
        y_offset -= (ROW_H + GAP)

        # 3. 缩放
        self.val_s, self.slider_s = self._create_slider_row(
            self.localized['label_s'], y_offset, 0.0, 200.0, "hanziScaleChanged:"
        )
        y_offset -= (ROW_H + GAP)

        # 4. 旋转
        self.val_r, self.slider_r = self._create_slider_row(
            self.localized['label_r'], y_offset, -180.0, 180.0, "hanziRotateChanged:"
        )
        y_offset -= (ROW_H + GAP)

        # 5. X 偏移
        self.val_x, self.slider_x = self._create_slider_row(
            self.localized['label_x'], y_offset, -999.0, 999.0, "hanziOffsetX:"
        )
        y_offset -= (ROW_H + GAP)

        # 6. Y 偏移
        self.val_y, self.slider_y = self._create_slider_row(
            self.localized['label_y'], y_offset, -999.0, 999.0, "hanziOffsetY:"
        )
        y_offset -= (ROW_H + GAP)

        # 7. 重设字体 / 重设变换（并排）
        btn_w = (WIDTH - (PAD_X * 2) - GAP) / 2.0

        self.resetFontBtn = NSButton.alloc().initWithFrame_(
            NSMakeRect(PAD_X, y_offset, btn_w, ROW_H)
        )
        self.resetFontBtn.setTitle_(self.localized['btn_reset_font'])
        self.resetFontBtn.setBezelStyle_(NSBezelStyleRounded)
        self.resetFontBtn.setControlSize_(NSControlSizeSmall)
        self.resetFontBtn.setAutoresizingMask_(NSViewWidthSizable | NSViewMaxXMargin)
        self.resetFontBtn.setTarget_(self)
        self.resetFontBtn.setAction_("hanziResetFont:")
        self._view.addSubview_(self.resetFontBtn)

        self.resetTransformBtn = NSButton.alloc().initWithFrame_(
            NSMakeRect(PAD_X + btn_w + GAP, y_offset, btn_w, ROW_H)
        )
        self.resetTransformBtn.setTitle_(self.localized['btn_reset_transform'])
        self.resetTransformBtn.setBezelStyle_(NSBezelStyleRounded)
        self.resetTransformBtn.setControlSize_(NSControlSizeSmall)
        self.resetTransformBtn.setAutoresizingMask_(NSViewWidthSizable | NSViewMinXMargin)
        self.resetTransformBtn.setTarget_(self)
        self.resetTransformBtn.setAction_("hanziResetTransform:")
        self._view.addSubview_(self.resetTransformBtn)

        self.dialog = view
        self.min = HEIGHT
        self.max = HEIGHT

        Glyphs.addCallback(self.update, UPDATEINTERFACE)
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            self, "hanziDefaultsChanged:", NSUserDefaultsDidChangeNotification, None
        )

    @objc.python_method
    def _create_slider_row(self, label_text, y_offset, min_v, max_v, action_str):
        lbl = NSTextField.alloc().initWithFrame_(NSMakeRect(PAD_X, y_offset, 40, ROW_H))
        lbl.setStringValue_(label_text)
        lbl.setBezeled_(False)
        lbl.setDrawsBackground_(False)
        lbl.setEditable_(False)
        lbl.setSelectable_(False)
        lbl.setFont_(NSFont.systemFontOfSize_(11))
        self._view.addSubview_(lbl)

        val = NSTextField.alloc().initWithFrame_(NSMakeRect(PAD_X + 40, y_offset, 45, ROW_H))
        val.setControlSize_(NSControlSizeSmall)
        val.setFont_(NSFont.monospacedSystemFontOfSize_weight_(NSFont.smallSystemFontSize(), 0.0))
        val.setAlignment_(NSTextAlignmentCenter)
        val.setBezeled_(True)
        val.setEditable_(False)
        self._view.addSubview_(val)

        slider = NSSlider.alloc().initWithFrame_(
            NSMakeRect(PAD_X + 90, y_offset, WIDTH - (PAD_X * 2) - 90, ROW_H)
        )
        slider.setMinValue_(min_v)
        slider.setMaxValue_(max_v)
        slider.setControlSize_(NSControlSizeSmall)
        slider.setAutoresizingMask_(NSViewWidthSizable)
        slider.setTarget_(self)
        slider.setAction_(action_str)
        self._view.addSubview_(slider)

        return val, slider

    @objc.python_method
    def _populate_font_menu(self) -> None:
        """构建字体下拉列表，显示本地化名称，内部保存家族名。"""
        font_manager = NSFontManager.sharedFontManager()
        all_families = sorted(font_manager.availableFontFamilies())

        self.fontPopUp.removeAllItems()
        self.fontPopUp.addItemWithTitle_("-- Select Font --")
        self._font_display_to_name = {}

        for fam in all_families:
            display = fam
            try:
                if hasattr(font_manager, "localizedNameForFamily_face_"):
                    loc = font_manager.localizedNameForFamily_face_(fam, None)
                    if loc:
                        display = str(loc)
                else:
                    f = NSFont.fontWithName_size_(fam, 12)
                    if f is not None:
                        dn = f.displayName()
                        if dn:
                            display = str(dn)
            except Exception:
                pass

            # 若显示名重复，加后缀区分
            title = display
            if title in self._font_display_to_name:
                title = f"{display} ({fam})"

            self._font_display_to_name[title] = fam
            self.fontPopUp.addItemWithTitle_(title)

    @objc.python_method
    def __del__(self) -> None:
        try:
            Glyphs.removeCallback(self.update)
            NSNotificationCenter.defaultCenter().removeObserver_(self)
        except Exception:
            pass

    @objc.python_method
    def update(self, sender: object = None) -> None:
        try:
            self._sync()
        except Exception:
            traceback.print_exc()

    @objc.python_method
    def _sync(self, force: bool = False) -> None:
        prefs = core.prefs()
        state = (prefs.font_name, prefs.color, prefs.alpha_scale,
                 prefs.offset_x, prefs.offset_y, prefs.scale, prefs.rotate)
        if state == self._last_state and not force:
            return
        self._last_state = state

        # 字体下拉：首次构建，之后根据 prefs 选中对应项
        if self.fontPopUp.numberOfItems() == 0:
            self._populate_font_menu()

        found_idx = -1
        for i, title in enumerate(self._font_display_to_name.keys()):
            if self._font_display_to_name[title] == prefs.font_name:
                found_idx = i + 1  # +1 因为有 "-- Select Font --"
                break
        if found_idx != -1:
            self.fontPopUp.selectItemAtIndex_(found_idx)
        else:
            self.fontPopUp.selectItemAtIndex_(0)

        r, g, b = prefs.color
        # 颜色选择器只负责 RGB，Alpha 强制设为 1.0
        self.colorWell.setColor_(NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0))
        self.fillSlider.setDoubleValue_(prefs.alpha_scale)

        self.slider_x.setDoubleValue_(prefs.offset_x)
        self.val_x.setStringValue_(f"{prefs.offset_x:.0f}")

        self.slider_y.setDoubleValue_(prefs.offset_y)
        self.val_y.setStringValue_(f"{prefs.offset_y:.0f}")

        self.slider_s.setDoubleValue_(prefs.scale * 100)
        self.val_s.setStringValue_(f"{prefs.scale * 100:.0f}%")

        self.slider_r.setDoubleValue_(prefs.rotate)
        self.val_r.setStringValue_(f"{prefs.rotate:.0f}°")

    @objc.python_method
    def _save(self, changes: dict[str, object]) -> None:
        saved = [core.save(core.prefs(), name, value) for name, value in changes.items()]
        if any(saved):
            Glyphs.redraw()
        self._sync(force=True)

    def hanziFontChanged_(self, sender: Any) -> None:
        try:
            title = sender.titleOfSelectedItem()
            if title and title in self._font_display_to_name:
                self._save({"font_name": self._font_display_to_name[title]})
            else:
                self._save({"font_name": ""})
        except Exception:
            traceback.print_exc()

    def hanziColor_(self, sender: Any) -> None:
        try:
            color = sender.color()
            rgb = color.colorUsingColorSpace_(NSColorSpace.deviceRGBColorSpace()) if color is not None else None
            if rgb is not None:
                # 只保存 RGB，不保存 opacity
                self._save({
                    "color": (float(rgb.redComponent()),
                              float(rgb.greenComponent()),
                              float(rgb.blueComponent()))
                })
        except Exception:
            traceback.print_exc()

    def hanziFillAlphaChanged_(self, sender: Any) -> None:
        try:
            self._save({"alpha_scale": float(sender.doubleValue())})
        except Exception:
            traceback.print_exc()

    def hanziOffsetX_(self, sender: Any) -> None:
        try:
            self._save({"offset_x": float(sender.doubleValue())})
        except Exception:
            pass

    def hanziOffsetY_(self, sender: Any) -> None:
        try:
            self._save({"offset_y": float(sender.doubleValue())})
        except Exception:
            pass

    def hanziScaleChanged_(self, sender: Any) -> None:
        try:
            self._save({"scale": float(sender.doubleValue()) / 100.0})
        except Exception:
            pass

    def hanziRotateChanged_(self, sender: Any) -> None:
        try:
            self._save({"rotate": float(sender.doubleValue())})
        except Exception:
            pass

    def hanziResetFont_(self, sender: Any) -> None:
        try:
            core.reset_font(core.prefs())
            self._sync(force=True)
            self._view.window().makeFirstResponder_(None)
            self.performSelector_withObject_afterDelay_("forceRedrawCanvas:", None, 0.01)
        except Exception:
            traceback.print_exc()

    def hanziResetTransform_(self, sender: Any) -> None:
        try:
            core.reset_transform(core.prefs())
            self._sync(force=True)
            self._view.window().makeFirstResponder_(None)
            self.performSelector_withObject_afterDelay_("forceRedrawCanvas:", None, 0.01)
        except Exception:
            traceback.print_exc()

    def forceRedrawCanvas_(self, sender: Any) -> None:
        try:
            Glyphs.redraw()
        except Exception:
            pass

    def hanziDefaultsChanged_(self, notification: Any) -> None:
        self.performSelectorOnMainThread_withObject_waitUntilDone_("hanziCheckReporter:", None, False)

    def hanziCheckReporter_(self, _sender: Any) -> None:
        try:
            if core.reload(core.prefs(), "width_diff"):
                Glyphs.redraw()
        except Exception:
            traceback.print_exc()