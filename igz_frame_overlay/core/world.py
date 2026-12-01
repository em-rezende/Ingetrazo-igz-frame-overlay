# ARQUIVO: core/world.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — dynamic access to the active project."""

from typing import Any


def active_scene(app: Any) -> Any:
    return getattr(app, "scene", None)


def active_viewport(app: Any) -> Any:
    return getattr(app, "viewport", None)