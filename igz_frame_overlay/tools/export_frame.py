# ARQUIVO: tools/export_frame.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — export cropped active viewport without overlay."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, QRect, QSettings, QStandardPaths
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

from _igz_frame_overlay_core import tr
from _igz_frame_overlay_core.limits import validate_dimensions
from _igz_frame_overlay_core.overlay import (
    OverlayConfig,
    resolve_viewport_widget,
    compute_frame_rect,
)
from _igz_frame_overlay_core.scenes_store import sanitize_filename_part

_LAST_DIR_KEY = "plugins/igz_frame_overlay/last_export_dir"


def _initial_export_path(default_filename: str) -> str:
    settings = QSettings()
    docs_dir = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    if not docs_dir:
        docs_dir = os.path.expanduser("~")
    last_dir = settings.value(_LAST_DIR_KEY, docs_dir, type=str)
    if not last_dir or not os.path.isdir(last_dir):
        last_dir = docs_dir
    return os.path.join(last_dir, default_filename)


def _scaled_rect_for_pixmap(rect: QRect, dpr: float) -> QRect:
    scale = max(1.0, float(dpr or 1.0))
    return QRect(
        int(round(rect.x() * scale)),
        int(round(rect.y() * scale)),
        int(round(rect.width() * scale)),
        int(round(rect.height() * scale)),
    )


def _is_own_widget(widget: QWidget, panel) -> bool:
    if panel is not None and (widget is panel or panel.isAncestorOf(widget)):
        return True
    obj_name = (widget.objectName() or "").lower()
    return "frame_overlay" in obj_name or "frameoverlay" in obj_name


def _pause_other_overlays(vp_widget: QWidget, panel=None) -> list[tuple]:
    """Temporarily hide visible child QWidgets on the viewport during capture."""
    hidden: list[tuple] = []
    if vp_widget is None or not callable(getattr(vp_widget, "findChildren", None)):
        return hidden

    seen: set[int] = set()
    for child in vp_widget.findChildren(QWidget):
        if id(child) in seen or _is_own_widget(child, panel):
            continue
        seen.add(id(child))
        if child.isVisible():
            stopped_timers = []
            for attr in ("_timer", "timer"):
                tmr = getattr(child, attr, None)
                if (
                    tmr is not None
                    and callable(getattr(tmr, "isActive", None))
                    and tmr.isActive()
                ):
                    tmr.stop()
                    stopped_timers.append(tmr)
            child.hide()
            hidden.append((child, stopped_timers))
    return hidden


def _resume_other_overlays(hidden: list[tuple]) -> None:
    for child, stopped_timers in hidden:
        try:
            child.show()
            child.raise_()
        except Exception:
            pass
        for tmr in stopped_timers:
            try:
                tmr.start()
            except Exception:
                pass


def run(app, params: dict):
    cfg: OverlayConfig = params.get("config") or OverlayConfig()
    fmt: str = str(params.get("format") or "png").lower()
    scale_to_target: bool = bool(params.get("scale_to_target", True))
    panel = params.get("panel")
    controller = params.get("overlay_controller")

    try:
        target_w, target_h = validate_dimensions(cfg.width, cfg.height)
    except ValueError as exc:
        if panel and hasattr(panel, "log_error"):
            panel.log_error(str(exc))
        QMessageBox.warning(app.window, tr("Framing"), str(exc))
        return

    vp_widget = resolve_viewport_widget(app)
    if vp_widget is None:
        msg = tr("Viewport widget not found.")
        if panel and hasattr(panel, "log_error"):
            panel.log_error(msg)
        QMessageBox.warning(app.window, tr("Framing"), msg)
        return

    logical_rect = compute_frame_rect(vp_widget.rect(), cfg)

    raw_scene_name = params.get("scene_name") or cfg.scene_name or "Scene_1"
    scene_token = sanitize_filename_part(raw_scene_name, fallback="Scene_1")
    default_name = f"{scene_token}_{target_w}x{target_h}.{fmt}"

    start_path = _initial_export_path(default_name)
    ext_filter = (
        "PNG (*.png);;JPEG (*.jpg *.jpeg)"
        if fmt == "png"
        else "JPEG (*.jpg *.jpeg);;PNG (*.png)"
    )
    file_path, _ = QFileDialog.getSaveFileName(
        app.window,
        tr("Export cropped scene"),
        start_path,
        ext_filter,
    )
    if not file_path:
        if panel and hasattr(panel, "log_info"):
            panel.log_info(tr("Export cancelled."))
        return

    QSettings().setValue(_LAST_DIR_KEY, os.path.dirname(file_path))

    hidden_overlays: list[tuple] = []

    if controller is not None and hasattr(controller, "set_export_suppressed"):
        controller.set_export_suppressed(True)
    hidden_overlays = _pause_other_overlays(vp_widget, panel)
    QApplication.processEvents()

    try:
        vp_widget.repaint()
        QApplication.processEvents()
        full_pixmap = vp_widget.grab()
        dpr = full_pixmap.devicePixelRatio() or vp_widget.devicePixelRatioF() or 1.0
        phys_rect = _scaled_rect_for_pixmap(logical_rect, dpr).intersected(
            QRect(0, 0, full_pixmap.width(), full_pixmap.height())
        )
        cropped = full_pixmap.copy(phys_rect)
        if scale_to_target:
            cropped = cropped.scaled(
                target_w,
                target_h,
                Qt.IgnoreAspectRatio,
                Qt.SmoothTransformation,
            )
        if not cropped.save(file_path):
            raise RuntimeError(tr("Failed to write image file."))
    except Exception as exc:
        if panel and hasattr(panel, "log_error"):
            panel.log_error(str(exc))
        QMessageBox.critical(app.window, tr("Framing"), str(exc))
        return
    finally:
        _resume_other_overlays(hidden_overlays)
        if controller is not None and hasattr(controller, "set_export_suppressed"):
            controller.set_export_suppressed(False)

    if panel and hasattr(panel, "log_ok"):
        panel.log_ok(
            tr("Exported: {p} ({w}x{h}).").format(
                p=file_path, w=cropped.width(), h=cropped.height()
            )
        )
    QMessageBox.information(
        app.window,
        tr("Framing"),
        tr("Image exported successfully:\n{p}").format(p=file_path),
    )