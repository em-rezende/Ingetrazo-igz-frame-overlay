# ARQUIVO: core/overlay.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — rendering via app.add_overlay(viewport, painter)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter, QColor, QPen, QFont
from PySide6.QtWidgets import QWidget


@dataclass
class OverlayConfig:
    enabled: bool = True
    width: int = 1920
    height: int = 1080
    fit_mode: str = "fit"          # "fit" | "fill" | "scale"
    scale_pct: int = 85
    mask_opacity: int = 140        # 0..255
    show_thirds: bool = True
    show_label: bool = True
    border_hex: str = "#00d4ff"
    scene_name: str = ""


def resolve_viewport_widget(viewport_or_app) -> Optional[QWidget]:
    """Resolve the active viewport QWidget dynamically."""
    vp = getattr(viewport_or_app, "viewport", viewport_or_app)
    if vp is None:
        return None
    if isinstance(vp, QWidget):
        return vp
    for attr in ("widget", "gl_widget", "view", "canvas", "_widget"):
        candidate = getattr(vp, attr, None)
        if isinstance(candidate, QWidget):
            return candidate
    return None


def compute_frame_rect(viewport_rect: QRect, cfg: OverlayConfig) -> QRect:
    """Compute the logical frame QRect inside viewport_rect preserving aspect ratio."""
    vw = max(1, viewport_rect.width())
    vh = max(1, viewport_rect.height())
    aspect = max(0.01, float(cfg.width) / max(1.0, float(cfg.height)))

    if cfg.fit_mode == "fill":
        if (vw / vh) >= aspect:
            fw = vw
            fh = int(round(fw / aspect))
        else:
            fh = vh
            fw = int(round(fh * aspect))
    elif cfg.fit_mode == "scale":
        factor = max(0.10, min(1.0, cfg.scale_pct / 100.0))
        max_w = int(round(vw * factor))
        max_h = int(round(vh * factor))
        if (max_w / max(1, max_h)) >= aspect:
            fh = max_h
            fw = int(round(fh * aspect))
        else:
            fw = max_w
            fh = int(round(fw / aspect))
    else:  # "fit"
        if (vw / vh) >= aspect:
            fh = vh
            fw = int(round(fh * aspect))
        else:
            fw = vw
            fh = int(round(fw / aspect))

    fw = max(16, fw)
    fh = max(16, fh)
    x = viewport_rect.x() + (vw - fw) // 2
    y = viewport_rect.y() + (vh - fh) // 2
    return QRect(x, y, fw, fh)


def draw_overlay_on_painter(painter: QPainter, rect: QRect, cfg: OverlayConfig) -> None:
    """Draw outer mask, frame border, rule-of-thirds guides, and resolution badge."""
    if painter is None or not cfg.enabled or rect.width() <= 1 or rect.height() <= 1:
        return

    painter.save()
    try:
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        painter.setRenderHint(QPainter.Antialiasing, True)

        frame = compute_frame_rect(rect, cfg)

        opacity = max(0, min(255, int(cfg.mask_opacity)))
        if opacity > 0:
            mask_color = QColor(0, 0, 0, opacity)
            painter.setPen(Qt.NoPen)
            if frame.top() > rect.top():
                painter.fillRect(
                    QRect(rect.left(), rect.top(), rect.width(), frame.top() - rect.top()),
                    mask_color,
                )
            if frame.bottom() < rect.bottom():
                painter.fillRect(
                    QRect(
                        rect.left(),
                        frame.bottom() + 1,
                        rect.width(),
                        rect.bottom() - frame.bottom(),
                    ),
                    mask_color,
                )
            if frame.left() > rect.left():
                painter.fillRect(
                    QRect(
                        rect.left(),
                        frame.top(),
                        frame.left() - rect.left(),
                        frame.height(),
                    ),
                    mask_color,
                )
            if frame.right() < rect.right():
                painter.fillRect(
                    QRect(
                        frame.right() + 1,
                        frame.top(),
                        rect.right() - frame.right(),
                        frame.height(),
                    ),
                    mask_color,
                )

        border_col = QColor(cfg.border_hex or "#00d4ff")
        if not border_col.isValid():
            border_col = QColor("#00d4ff")
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(border_col, 2))
        painter.drawRect(frame)

        if cfg.show_thirds and frame.width() > 30 and frame.height() > 30:
            guide_pen = QPen(
                QColor(border_col.red(), border_col.green(), border_col.blue(), 95),
                1,
            )
            painter.setPen(guide_pen)
            x1 = frame.left() + frame.width() // 3
            x2 = frame.left() + (2 * frame.width()) // 3
            y1 = frame.top() + frame.height() // 3
            y2 = frame.top() + (2 * frame.height()) // 3
            painter.drawLine(x1, frame.top(), x1, frame.bottom())
            painter.drawLine(x2, frame.top(), x2, frame.bottom())
            painter.drawLine(frame.left(), y1, frame.right(), y1)
            painter.drawLine(frame.left(), y2, frame.right(), y2)

        if cfg.show_label:
            ratio_val = cfg.width / max(1, cfg.height)
            prefix = f"[{cfg.scene_name}] " if cfg.scene_name else ""
            label = f"{prefix}{cfg.width}x{cfg.height} ({ratio_val:.2f}:1)"
            font = QFont()
            font.setPointSize(9)
            font.setBold(True)
            painter.setFont(font)

            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(label) + 12
            th = fm.height() + 6
            lx = frame.left() + 6
            ly = frame.top() + 6 if frame.top() + th + 6 < rect.bottom() else rect.top() + 4

            bg_rect = QRect(lx, ly, tw, th)
            painter.setPen(Qt.NoPen)
            painter.fillRect(bg_rect, QColor(15, 20, 28, 195))
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(border_col, 1))
            painter.drawRect(bg_rect)
            painter.setPen(QColor("#f3f4f6"))
            painter.drawText(
                bg_rect.adjusted(6, 0, -6, 0),
                Qt.AlignVCenter | Qt.AlignLeft,
                label,
            )
    finally:
        painter.restore()


class ViewportOverlayController:
    """Controller feeding app.add_overlay(viewport, painter)."""

    def __init__(self, app):
        self._app = app
        self._cfg = OverlayConfig()
        self._export_suppressed = False
        self._registered = False

    @property
    def config(self) -> OverlayConfig:
        return self._cfg

    def register(self) -> bool:
        if self._registered:
            return True
        add_overlay = getattr(self._app, "add_overlay", None)
        if callable(add_overlay):
            add_overlay(self._on_paint_overlay)
            self._registered = True
            return True
        return False

    def _on_paint_overlay(self, viewport, painter: QPainter):
        if self._export_suppressed or not self._cfg.enabled:
            return
        w = resolve_viewport_widget(viewport)
        rect = (
            w.rect()
            if w is not None
            else QRect(0, 0, painter.device().width(), painter.device().height())
        )
        draw_overlay_on_painter(painter, rect, self._cfg)

    def update_config(self, cfg: OverlayConfig):
        self._cfg = cfg
        self.refresh()

    def set_export_suppressed(self, suppressed: bool):
        self._export_suppressed = bool(suppressed)
        self.refresh()

    def refresh(self):
        vp = getattr(self._app, "viewport", None)
        w = resolve_viewport_widget(vp) if vp is not None else None
        if w is not None:
            try:
                w.update()
            except Exception:
                pass
        if vp is not None and vp is not w:
            for method_name in ("update", "repaint", "request_redraw", "refresh"):
                fn = getattr(vp, method_name, None)
                if callable(fn):
                    try:
                        fn()
                        break
                    except Exception:
                        pass