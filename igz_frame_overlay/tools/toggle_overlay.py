# ARQUIVO: tools/toggle_overlay.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — toggle viewport overlay visibility."""

from _igz_frame_overlay_core import tr


def run(app, params: dict):
    panel = params.get("panel")
    controller = params.get("overlay_controller")
    if panel is not None and hasattr(panel, "toggle_overlay"):
        panel.toggle_overlay()
        return
    if controller is not None:
        controller.config.enabled = not controller.config.enabled
        controller.refresh()
        if panel and hasattr(panel, "log_info"):
            state = tr("enabled") if controller.config.enabled else tr("disabled")
            panel.log_info(tr("Overlay {state}.").format(state=state))