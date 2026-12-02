# -*- coding: utf-8 -*-
"""
HanZi Reference Plugin - Entry Point
"""

from __future__ import annotations
import traceback

import HanziRenderer
try:
    import HanziInterface
except Exception:
    traceback.print_exc()

# Glyphs 会通过 Info.plist 的 Principal Classes 自动加载相关类