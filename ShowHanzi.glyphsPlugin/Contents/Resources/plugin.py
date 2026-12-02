"""ShowHanzi.glyphsPlugin: imports the reporter and the palette so Glyphs' loader finds the classes listed in
Info.plist's Principal Classes.

Based on AZ Shadow by Hugo Jourdan (https://github.com/azerty-typefaces/AZ-Shadow)
Licensed under the Apache License 2.0.

"""

from __future__ import annotations

import os
import sys
import traceback

import objc
from GlyphsApp.plugins import GeneralPlugin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hanzi_reporter
try:
    import hanzi_palette
except Exception:
    traceback.print_exc()
    class ShowHanziPalette(GeneralPlugin):
        @objc.python_method
        def settings(self) -> None:
            return