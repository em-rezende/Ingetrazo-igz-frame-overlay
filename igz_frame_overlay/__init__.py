# ARQUIVO: __init__.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — plugin entry point (ExtensionApp API v2)."""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback
import types

from PySide6.QtCore import Qt, QEvent, QSettings, QSize, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMessageBox, QToolBar

_HERE = os.path.dirname(os.path.abspath(__file__))

KEY = "igz_frame_overlay"
TITLE = "Frame Overlay"
VERSION = "1.1.0"

TOOLBAR_OBJECT_NAME = f"{KEY}_toolbar"
SETTINGS_KEY_POS = f"plugins/{KEY}/toolbar_pos"
SETTINGS_KEY_VISIBLE = f"plugins/{KEY}/toolbar_visible"
SETTINGS_KEY_PLACED = f"plugins/{KEY}/toolbar_placed"


def _load_package(pkg_name, folder):
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]

    stub = types.ModuleType(pkg_name)
    stub.__path__ = [os.path.join(_HERE, folder)]
    sys.modules[pkg_name] = stub

    init_path = os.path.join(_HERE, folder, "__init__.py")
    if os.path.isfile(init_path):
        spec = importlib.util.spec_from_file_location(pkg_name, init_path)
        pkg = importlib.util.module_from_spec(spec)
        pkg.__path__ = stub.__path__
        sys.modules[pkg_name] = pkg
        spec.loader.exec_module(pkg)
        return pkg

    return stub


_load_package("_igz_frame_overlay_core", "core")
_load_package("_igz_frame_overlay_tools", "tools")

from _igz_frame_overlay_core import (          # noqa: E402
    apply_icon_size,
    load_icon,
    tr,
)
from _igz_frame_overlay_core.panel import make_panel  # noqa: E402
from _igz_frame_overlay_core.overlay import ViewportOverlayController  # noqa: E402
from _igz_frame_overlay_tools import ALL as TOOLS  # noqa: E402


def _area_name(area):
    if area == Qt.LeftToolBarArea:
        return "left"
    if area == Qt.RightToolBarArea:
        return "right"
    if area == Qt.BottomToolBarArea:
        return "bottom"
    return "top"


def _area_from_name(name):
    return {
        "left": Qt.LeftToolBarArea,
        "right": Qt.RightToolBarArea,
        "bottom": Qt.BottomToolBarArea,
    }.get(name, Qt.TopToolBarArea)


def _install_position_saver(window, toolbar, settings):
    from PySide6.QtCore import QObject

    old_saver = getattr(toolbar, "_igz_frame_overlay_saver", None)
    if old_saver is not None:
        try:
            toolbar.removeEventFilter(old_saver)
        except Exception:
            pass

    class _PositionSaver(QObject):
        def __init__(self):
            super().__init__(toolbar)
            self._prev_area = window.toolBarArea(toolbar)
            self._prev_visible = toolbar.isVisible()

        def eventFilter(self, obj, event):  # noqa: N802
            try:
                if event.type() == QEvent.Move:
                    area = window.toolBarArea(toolbar)
                    if area != self._prev_area:
                        self._prev_area = area
                        settings.setValue(SETTINGS_KEY_POS, _area_name(area))
                elif event.type() == QEvent.Hide:
                    if self._prev_visible:
                        self._prev_visible = False
                        settings.setValue(SETTINGS_KEY_VISIBLE, False)
                elif event.type() == QEvent.Show:
                    if not self._prev_visible:
                        self._prev_visible = True
                        settings.setValue(SETTINGS_KEY_VISIBLE, True)
            except Exception:
                pass
            return False

    saver = _PositionSaver()
    toolbar.installEventFilter(saver)
    toolbar._igz_frame_overlay_saver = saver


def _force_toolbar_visible(window, toolbar):
    """Força a toolbar ao topo e reempacota se o IngeTrazo a tiver empurrado
    para fora da janela (pos x/y fora do retângulo).
    """
    try:
        add_toolbar = getattr(window, "addToolBar", None)
        if callable(add_toolbar):
            add_toolbar(Qt.TopToolBarArea, toolbar)
        toolbar.setVisible(True)
        toolbar.show()
        toolbar.raise_()
    except Exception:
        traceback.print_exc()
    for name in ("_pack_toolbars", "_wrap_toolbar_rows", "_place_new_toolbars"):
        fn = getattr(window, name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass


def _place_toolbar(window, toolbar):
    """Adiciona a toolbar ao topo, limpando a posição salva.

    O IngeTrazo guarda a posição em ``plugins/igz_frame_overlay/toolbar_pos`` e
    às vezes re-empacota toolbars em coordenadas fora da janela. Limpar a
    posição + re-adicionar ao topo + reempacotar evita esse bug.
    """
    try:
        st = QSettings()
        st.remove(SETTINGS_KEY_POS)
        st.setValue(SETTINGS_KEY_VISIBLE, True)
        st.setValue(SETTINGS_KEY_PLACED, True)
    except Exception:
        pass

    try:
        add_toolbar = getattr(window, "addToolBar", None)
        if callable(add_toolbar):
            add_toolbar(Qt.TopToolBarArea, toolbar)
        toolbar.setVisible(True)
        toolbar.show()
        toolbar.raise_()
    except Exception:
        traceback.print_exc()

    QTimer.singleShot(0, lambda: _force_toolbar_visible(window, toolbar))
    QTimer.singleShot(250, lambda: _force_toolbar_visible(window, toolbar))

    try:
        _install_position_saver(window, toolbar, QSettings())
    except Exception:
        pass


def setup(app) -> None:
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QApplication

    window = app.window

    overlay_ctrl = ViewportOverlayController(app)
    overlay_ctrl.register()

    panel = make_panel(app, window)
    overlay_ctrl.update_config(panel.overlay_config())
    panel.config_changed.connect(overlay_ctrl.update_config)

    from _igz_frame_overlay_tools.export_frame import run as export_run

    panel.export_requested.connect(
        lambda payload, p=panel, oc=overlay_ctrl: export_run(
            app, {**payload, "panel": p, "overlay_controller": oc}
        )
    )

    dock = None
    add_panel = getattr(app, "add_panel", None)
    if callable(add_panel):
        panel_icon = load_icon("tab_panel", window)
        if panel_icon.isNull():
            panel_icon = load_icon("toggle_overlay", window)
        try:
            dock = add_panel(
                tr(TITLE),
                panel,
                name=KEY,
                icon=panel_icon if not panel_icon.isNull() else None,
                stretch=1,
            )
        except TypeError:
            dock = add_panel(tr(TITLE), panel, name=KEY, stretch=1)
        if dock is not None and not panel_icon.isNull() and hasattr(dock, "setWindowIcon"):
            dock.setWindowIcon(panel_icon)

    on_doc_changed = getattr(app, "on_document_changed", None)
    if callable(on_doc_changed):
        on_doc_changed(panel.on_document_changed)

    on_doc_closed = getattr(app, "on_document_closed", None)
    if callable(on_doc_closed):
        on_doc_closed(lambda _scene: overlay_ctrl.refresh())

    submenu = None
    add_menu = getattr(app, "add_menu", None)
    if callable(add_menu):
        try:
            submenu = add_menu(tr(TITLE))
        except Exception:
            submenu = None

    def _panel_target():
        if dock is not None:
            return dock
        return panel

    def _is_panel_shown() -> bool:
        target = _panel_target()
        if target is None:
            return False
        is_vis = getattr(target, "isVisible", None)
        return bool(is_vis()) if callable(is_vis) else False

    def _toggle_or_show_panel(force_show: bool = False):
        target = _panel_target()
        if target is None:
            return
        if not force_show and _is_panel_shown():
            hide_fn = getattr(target, "hide", None)
            if callable(hide_fn):
                hide_fn()
            return
        show_panel = getattr(app, "show_panel", None)
        if callable(show_panel) and dock is not None:
            show_panel(dock)
        else:
            if hasattr(target, "setVisible"):
                target.setVisible(True)
            if hasattr(target, "raise_"):
                target.raise_()

    toolbar = QToolBar(tr(TITLE), window)
    toolbar.setObjectName(TOOLBAR_OBJECT_NAME)
    toolbar.setWindowTitle(tr(TITLE))
    toolbar.setToolButtonStyle(Qt.ToolButtonIconOnly)

    # Tamanho oficial do IngeTrazo (Preferences ▸ General ▸ Toolbar icons:
    # Small 20 px — padrão —, Normal 24 px, Large 32 px, Extra large 40 px),
    # lido via views.icons.toolbar_icon_px().
    apply_icon_size(toolbar)

    # Reaplica quando o usuário muda a preferência em runtime.
    def _sync_toolbar_icon_size(*_a, **_k):
        apply_icon_size(toolbar)
    try:
        window.iconSizeChanged.connect(_sync_toolbar_icon_size)
    except Exception:
        pass

    toolbar_actions: list[tuple[QAction, str]] = []
    act_toggle: QAction | None = None

    act_panel = QAction(load_icon("panel", window), tr("Show Panel"), window)
    act_panel.setCheckable(True)
    act_panel.setToolTip(tr("Show or hide the framing panel."))
    act_panel.triggered.connect(lambda _c=False: _toggle_or_show_panel(force_show=False))
    toolbar.addAction(act_panel)
    toolbar_actions.append((act_panel, "panel"))
    if submenu is not None:
        submenu.addAction(act_panel)

    def _sync_panel_action_state():
        act_panel.blockSignals(True)
        act_panel.setChecked(_is_panel_shown())
        act_panel.blockSignals(False)

    def _sync_overlay_action_state(cfg=None):
        if act_toggle is None:
            return
        enabled = (
            bool(cfg.enabled)
            if cfg is not None and hasattr(cfg, "enabled")
            else bool(panel.ck_overlay_enabled.isChecked())
        )
        act_toggle.blockSignals(True)
        act_toggle.setChecked(enabled)
        act_toggle.blockSignals(False)

    act_panel.setChecked(_is_panel_shown())

    commands = [
        {
            "separator_before": True,
            "name": "Toggle Overlay",
            "icon": "toggle_overlay",
            "tip": "Toggle viewport framing overlay visibility.",
            "tool": "toggle_overlay",
            "checkable": True,
        },
        {
            "name": "Export Crop",
            "icon": "export_crop",
            "tip": "Export cropped image according to the overlay.",
            "tool": "export_frame",
            "checkable": False,
        },
    ]

    for cmd in commands:
        if cmd.get("separator_before"):
            toolbar.addSeparator()
            if submenu is not None:
                submenu.addSeparator()

        name = cmd["name"]
        icon_name = cmd["icon"]
        tip = tr(cmd["tip"])
        action = QAction(load_icon(icon_name, window), tr(name), window)
        action.setToolTip(tip)
        action.setStatusTip(tip)
        if cmd.get("checkable"):
            action.setCheckable(True)
            if cmd["tool"] == "toggle_overlay":
                act_toggle = action
                action.setChecked(bool(panel.ck_overlay_enabled.isChecked()))
        toolbar_actions.append((action, icon_name))

        tool_mod = TOOLS.get(cmd["tool"])
        if tool_mod and hasattr(tool_mod, "run"):
            action.triggered.connect(
                lambda _c=False, t=tool_mod, p=panel, oc=overlay_ctrl: t.run(
                    app, {"panel": p, "overlay_controller": oc}
                )
            )
        else:
            action.triggered.connect(
                lambda _c=False, n=name: QMessageBox.information(
                    app.window, tr(TITLE), f"{n}: not implemented yet."
                )
            )

        toolbar.addAction(action)
        if submenu is not None:
            submenu.addAction(action)

    panel.config_changed.connect(_sync_overlay_action_state)
    panel.ck_overlay_enabled.toggled.connect(lambda _v: _sync_overlay_action_state())
    if dock is not None and hasattr(dock, "visibilityChanged"):
        dock.visibilityChanged.connect(lambda _vis: _sync_panel_action_state())
    elif hasattr(panel, "window") and callable(panel.window):
        panel_win = panel.window()
        if panel_win is not None and hasattr(panel_win, "visibilityChanged"):
            panel_win.visibilityChanged.connect(lambda _vis: _sync_panel_action_state())

    _last_light_state: list[bool | None] = [None]

    def _current_is_light() -> bool:
        app_inst = QApplication.instance()
        pal = (
            window.palette()
            if window is not None and hasattr(window, "palette")
            else (app_inst.palette() if app_inst is not None else None)
        )
        if pal is None:
            return False
        try:
            from PySide6.QtGui import QPalette

            return bool(pal.color(QPalette.Window).lightness() > 128)
        except Exception:
            return False

    def _refresh_icons(force: bool = False):
        is_light = _current_is_light()
        if not force and _last_light_state[0] == is_light:
            return
        _last_light_state[0] = is_light
        for act, ic_name in toolbar_actions:
            icon = load_icon(ic_name, window)
            if not icon.isNull():
                act.setIcon(icon)

    _icon_refresh_timer = QTimer(window)
    _icon_refresh_timer.setSingleShot(True)
    _icon_refresh_timer.setInterval(0)
    _icon_refresh_timer.timeout.connect(lambda: _refresh_icons(force=False))

    class _ThemeWatcher(QObject):
        def eventFilter(self, obj, event):  # noqa: N802
            if event.type() in (
                QEvent.PaletteChange,
                QEvent.StyleChange,
                QEvent.ApplicationPaletteChange,
            ):
                if not _icon_refresh_timer.isActive():
                    _icon_refresh_timer.start()
            return False

    theme_watcher = _ThemeWatcher(window)
    if window is not None:
        window.installEventFilter(theme_watcher)
    toolbar._igz_frame_overlay_theme_watcher = theme_watcher
    toolbar._igz_frame_overlay_icon_timer = _icon_refresh_timer

    _place_toolbar(window, toolbar)
    _refresh_icons(force=True)
    QTimer.singleShot(0, _sync_panel_action_state)
    QTimer.singleShot(0, _sync_overlay_action_state)