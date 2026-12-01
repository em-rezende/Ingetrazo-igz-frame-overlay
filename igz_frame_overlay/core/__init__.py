# ARQUIVO: core/__init__.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — pure helpers (i18n, icons, presets)."""

import json
import os

from PySide6.QtGui import QIcon, QPalette

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_ICONS_DIR = os.path.join(_PLUGIN_ROOT, "icons")
_I18N_DIR = os.path.join(_PLUGIN_ROOT, "i18n")

_SOURCE_LANG = "en"
_catalog: dict = {}
_catalog_cache: dict = {}
_active_lang = None

# Presets: (label, width_px, height_px, description)
DEFAULT_PRESETS = [
    ("Full HD (16:9)", 1920, 1080, "1920x1080 - 16:9"),
    ("HD Ready (16:9)", 1280, 720, "1280x720 - 16:9"),
    ("QHD / 2K (16:9)", 2560, 1440, "2560x1440 - 16:9"),
    ("4K UHD (16:9)", 3840, 2160, "3840x2160 - 16:9"),
    ("8K UHD (16:9)", 7680, 4320, "7680x4320 - 16:9"),
    ("WUXGA / Slide (16:10)", 1920, 1200, "1920x1200 - 16:10"),
    ("WQXGA (16:10)", 2560, 1600, "2560x1600 - 16:10"),
    ("Ultrawide FHD (21:9)", 2560, 1080, "2560x1080 - 21:9"),
    ("Ultrawide QHD (21:9)", 3440, 1440, "3440x1440 - 21:9"),
    ("Cinema Scope (2.39:1)", 2048, 858, "2048x858 - 2.39:1"),
    ("DCI 2K Flat (1.85:1)", 1998, 1080, "1998x1080 - 1.85:1"),
    ("DCI 4K Flat (1.85:1)", 3996, 2160, "3996x2160 - 1.85:1"),
    ("VGA (4:3)", 640, 480, "640x480 - 4:3"),
    ("SVGA (4:3)", 800, 600, "800x600 - 4:3"),
    ("XGA (4:3)", 1024, 768, "1024x768 - 4:3"),
    ("SXGA (5:4)", 1280, 1024, "1280x1024 - 5:4"),
    ("A4 Landscape (300 DPI)", 3508, 2480, "3508x2480 - A4 300dpi"),
    ("A4 Portrait (300 DPI)", 2480, 3508, "2480x3508 - A4 300dpi"),
    ("A3 Landscape (300 DPI)", 4961, 3508, "4961x3508 - A3 300dpi"),
    ("A3 Portrait (300 DPI)", 3508, 4961, "3508x4961 - A3 300dpi"),
    ("PAL SD (4:3)", 720, 576, "720x576 - PAL 50Hz"),
    ("PAL Widescreen (16:9)", 1024, 576, "1024x576 - PAL 16:9"),
    ("NTSC SD (4:3)", 720, 480, "720x480 - NTSC 60Hz"),
    ("NTSC Square Pixel", 640, 480, "640x480 - NTSC 1:1"),
    ("Square / Social (1:1)", 1080, 1080, "1080x1080 - 1:1"),
    ("Portrait Feed (4:5)", 1080, 1350, "1080x1350 - 4:5"),
    ("Vertical / Reels (9:16)", 1080, 1920, "1080x1920 - 9:16"),
]


def _plugin_lang() -> str:
    try:
        from core.i18n import current_language
        return current_language() or _SOURCE_LANG
    except Exception:
        return _SOURCE_LANG


def _load_catalog(lang: str) -> dict:
    if lang in _catalog_cache:
        return _catalog_cache[lang]
    catalog: dict = {}
    candidates = [lang]
    if "-" in lang:
        candidates.append(lang.replace("-", "_"))
    elif "_" in lang:
        candidates.append(lang.replace("_", "-"))

    for code in candidates:
        path = os.path.join(_I18N_DIR, f"{code}.json")
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                catalog = {
                    str(k): str(v)
                    for k, v in data.items()
                    if not str(k).startswith("_")
                }
                break
            except Exception:
                catalog = {}
    _catalog_cache[lang] = catalog
    return catalog


def tr(text: str, **kwargs) -> str:
    global _catalog, _active_lang
    lang = _plugin_lang()
    if lang != _active_lang:
        _active_lang = lang
        _catalog = {} if lang == _SOURCE_LANG else _load_catalog(lang)
    out = _catalog.get(text)
    if out is None:
        try:
            from core.i18n import tr as app_tr
            out = app_tr(text)
        except Exception:
            out = text
    if kwargs:
        try:
            out = out.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            out = text.format(**kwargs)
    return out


def load_icon(base_name: str, window=None) -> QIcon:
    if not base_name or not os.path.isdir(_ICONS_DIR):
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]
    is_dark = True
    try:
        if window is not None:
            bg = window.palette().color(QPalette.Window)
            is_dark = bg.lightness() < 128
    except Exception:
        pass
    candidates = (
        [base_name + "_light.svg", base_name + ".svg"]
        if is_dark
        else [base_name + ".svg", base_name + "_light.svg"]
    )
    for name in candidates:
        path = os.path.join(_ICONS_DIR, name)
        if os.path.isfile(path):
            return QIcon(path)
    return QIcon()