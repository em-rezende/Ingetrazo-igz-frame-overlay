# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — pure helpers (i18n, theme-aware icons, presets, icon size)."""

import json
import os

from PySide6.QtCore import QByteArray, QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QIconEngine,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_ICONS_DIR = os.path.join(_PLUGIN_ROOT, "icons")
_I18N_DIR = os.path.join(_PLUGIN_ROOT, "i18n")

_SOURCE_LANG = "en"
_catalog: dict = {}
_catalog_cache: dict = {}
_active_lang = None

_svg_cache: dict[str, str] = {}
_renderer_cache: dict[tuple[str, str, str], QSvgRenderer] = {}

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


# --------------------------------------------------------------------------- i18n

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


# --------------------------------------------------------------------------- theme colours

def _theme_ink() -> QColor:
    """Cor das linhas: respeita 'Icon line colour' e o tema Light/Dark."""
    try:
        from views.theme import icon_ink
        c = icon_ink()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    try:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            return app.palette().color(QPalette.ColorRole.WindowText)
    except Exception:
        pass
    return QColor(40, 44, 52)


def _theme_accent() -> QColor:
    """Cor de destaque: respeita 'Accent colour'."""
    try:
        from views.theme import accent_color
        c = accent_color()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    return QColor(232, 116, 42)


# --------------------------------------------------------------------------- SVG theme engine

def _read_svg(path: str) -> str:
    if path in _svg_cache:
        return _svg_cache[path]
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception:
        text = ""
    _svg_cache[path] = text
    return text


def _renderer_for(path: str) -> QSvgRenderer:
    text = _read_svg(path)
    if not text:
        return QSvgRenderer()
    ink = _theme_ink().name()
    accent = _theme_accent().name()
    cache_key = (path, ink, accent)
    cached = _renderer_cache.get(cache_key)
    if cached is not None:
        return cached
    data = (
        text
        .replace("currentColor", ink)
        .replace("__ACCENT__", accent)
        .replace("var(--accent)", accent)
        .replace("var(--icon-accent)", accent)
    ).encode("utf-8")
    renderer = QSvgRenderer(QByteArray(data))
    if renderer.isValid():
        _renderer_cache[cache_key] = renderer
    return renderer


class _SvgThemeEngine(QIconEngine):
    """Desenha o SVG em qualquer tamanho com ink/accent atuais.

    A espessura do traço fica no viewBox do SVG e escala proporcionalmente
    ao tamanho pedido — mesma convenção dos ícones nativos do IngeTrazo.
    O ``paint()`` é vetorial (acompanha o devicePixelRatio do painter) e
    ``scaledPixmap()`` devolve o pixmap já na escala pedida, para os menus e
    estilos que desenham pixmaps em vez de pintar o ícone.
    """

    def __init__(self, svg_path: str) -> None:
        super().__init__()
        self._path = svg_path

    def clone(self):
        return _SvgThemeEngine(self._path)

    def key(self):
        return (
            f"igz_frame_overlay:{self._path}:"
            f"{_theme_ink().name()}:{_theme_accent().name()}"
        )

    def paint(self, painter, rect, mode, state):
        r = _renderer_for(self._path)
        if not r.isValid():
            return
        painter.save()
        if mode == QIcon.Disabled:
            painter.setOpacity(painter.opacity() * 0.35)
        painter.setRenderHint(QPainter.Antialiasing, True)
        r.render(painter, rect)
        painter.restore()

    def pixmap(self, size, mode, state):
        return self.scaledPixmap(size, mode, state, 1.0)

    def scaledPixmap(self, size, mode, state, scale):
        """Pixmap em ``scale`` px físicos por px lógico (nítido em HiDPI).

        O pixmap sai com o ``devicePixelRatio`` pedido, por isso o
        :class:`QPainter` desenha em pixels lógicos e o Qt o mostra no
        tamanho certo — igual ao ``mark_pixmap()`` do host.
        """
        dpr = max(1.0, float(scale or 1.0))
        width = max(1, int(round(size.width() * dpr)))
        height = max(1, int(round(size.height() * dpr)))
        pm = QPixmap(width, height)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        self.paint(p, QRect(0, 0, size.width(), size.height()), mode, state)
        p.end()
        return pm


def load_icon(base_name: str, window=None) -> QIcon:
    """Carrega um SVG que segue ink, Icon line colour e Accent do tema.

    Só existe o ícone padrão (``<base_name>.svg``) — não há mais variantes
    ``_light.svg``.
    """
    if not base_name or not os.path.isdir(_ICONS_DIR):
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]

    path = os.path.join(_ICONS_DIR, base_name + ".svg")
    if os.path.isfile(path):
        return QIcon(_SvgThemeEngine(path))
    return QIcon()


# --------------------------------------------------------------------------- icon size

def toolbar_icon_size() -> QSize:
    """Tamanho oficial dos ícones de toolbar do IngeTrazo (px).

    Lê a preferência via ``views.icons.toolbar_icon_px()``, que devolve o
    valor de Preferences ▸ General ▸ Toolbar icons — ``TOOLBAR_ICON_SIZES``
    do host: Small 20 px (padrão), Normal 24 px, Large 32 px, Extra large
    40 px. Cai para 24 px se o host não expuser a API.
    """
    try:
        from views.icons import toolbar_icon_px
        px = int(toolbar_icon_px())
        if px > 0:
            return QSize(px, px)
    except Exception:
        pass
    return QSize(24, 24)


def apply_icon_size(toolbar) -> None:
    """Aplica o tamanho oficial na QToolBar (idempotente)."""
    if toolbar is None:
        return
    try:
        size = toolbar_icon_size()
        if size.isValid():
            toolbar.setIconSize(size)
    except Exception:
        pass


__all__ = [
    "DEFAULT_PRESETS",
    "load_icon",
    "tr",
    "toolbar_icon_size",
    "apply_icon_size",
]