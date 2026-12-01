# ARQUIVO: core/limits.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — safety limits for dimensions and export."""

from _igz_frame_overlay_core import tr

MIN_WIDTH = 64
MIN_HEIGHT = 64
MAX_WIDTH = 15360
MAX_HEIGHT = 15360
MAX_PIXELS = 40_000_000


def validate_dimensions(width: int, height: int) -> tuple[int, int]:
    w = int(width)
    h = int(height)
    if not (MIN_WIDTH <= w <= MAX_WIDTH) or not (MIN_HEIGHT <= h <= MAX_HEIGHT):
        raise ValueError(
            tr("Dimensions out of allowed range ({min_w}..{max_w} px).").format(
                min_w=MIN_WIDTH, max_w=MAX_WIDTH
            )
        )
    if w * h > MAX_PIXELS:
        raise ValueError(
            tr("Resolution {w}x{h} ({px:,} px) exceeds the safe limit of {limit:,} pixels.").format(
                w=w, h=h, px=w * h, limit=MAX_PIXELS
            )
        )
    return w, h