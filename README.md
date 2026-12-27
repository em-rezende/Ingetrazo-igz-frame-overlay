# IngeTrazo Frame Overlay

- **Author:** Ezequiel M. Rezende
- **Date:** 2026-12-26
- **Version:** 1.1.0
- **License:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)
  (same as IngeTrazo — see [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

![Frame Overlay Overview](screenshots/igz_frame_overlay.png)

**Frame Overlay** is an extension plugin for **IngeTrazo** that displays real-time aspect-ratio and resolution framing guides directly over the active viewport, manages per-model saved scene views, and exports cropped images cleanly without overlay clutter.

## Key Features

- **Live Viewport Framing Overlay:** Renders an aspect-ratio frame with adjustable outer mask opacity, custom border color, optional rule-of-thirds guides, and an on-screen resolution/aspect badge.
- **Fit Modes & Presets:** Ships with built-in resolution presets (HD, Full HD, QHD/2K, 4K UHD, 8K UHD, 16:10, ultrawide, cinema, broadcast, print DPI, and social formats), custom dimensions, width/height swapping, and **Fit**, **Fill**, and **Scale** modes.
- **Per-Model Saved Scenes:** Saves framing settings alongside camera/viewport state per model/document, supports one-click applying and deletion, and can sync native scene names from IngeTrazo.
- **Clean Cropped Export:** Exports PNG or JPG crops of the framed region, optionally resizes output to exact pixel dimensions, enforces safe dimension/pixel limits, suppresses the Frame Overlay during capture, and temporarily hides visible child widget overlays (such as `NavCubeOverlay`) so exported frames stay clean.
- **Theme-Aware Icons & Localization:** Each action uses a single SVG whose stroke colour follows IngeTrazo's **Icon line colour** / Light-Dark theme (`views.theme.icon_ink()`) and whose filled areas follow **Accent colour** (`views.theme.accent_color()`) — no `_light` duplicates. Icons are drawn at IngeTrazo's toolbar size (`views.icons.toolbar_icon_px()`: **Small 20 px** (default), **Normal 24 px**, **Large 32 px**, **Extra large 40 px**), rendered crisp at the screen's device pixel ratio, and repaint when the preference or theme changes. Translations for `en`, `pt-BR`, `es`, `it`, `fr`, `de`, and `zh` are included.

## Directory Structure

```text
igz_frame_overlay/
│ __init__.py
│
├───core
│  ├─── limits.py
│  ├─── overlay.py
│  ├─── panel.py
│  ├─── scenes_store.py
│  ├─── world.py
│  └─── __init__.py
│
├───i18n
│  ├─── de.json
│  ├─── en.json
│  ├─── es.json
│  ├─── fr.json
│  ├─── it.json
│  ├─── pt-BR.json
│  └─── zh.json
│
├───tools
│  ├─── export_frame.py
│  ├─── toggle_overlay.py
│  └─── __init__.py
│
└───icons
   ├─── export_crop.svg
   ├─── panel.svg
   └─── toggle_overlay.svg
```

## Module Overview

- **`__init__.py`:** Plugin entry point (`setup(app)`), dynamic subpackage loader, dock panel registration, menu items, toolbar creation (`Show Panel`, `Toggle Overlay`, `Export Crop`) with the host icon size, and toolbar placement/visibility handling.
- **`core/__init__.py`:** Shared `DEFAULT_PRESETS`, localization lookup (`tr()`), theme-aware icon loading (`load_icon()` + `_SvgThemeEngine`), and the host icon size helpers (`toolbar_icon_size()`, `apply_icon_size()`).
- **`core/limits.py`:** Dimension and total pixel count validation (`MIN_WIDTH`, `MIN_HEIGHT`, `MAX_WIDTH`, `MAX_HEIGHT`, `MAX_PIXELS`).
- **`core/overlay.py`:** `OverlayConfig`, viewport widget resolution, aspect-ratio frame rectangle calculation (`fit`, `fill`, `scale`), `QPainter` rendering (`CompositionMode_SourceOver`), and `ViewportOverlayController`.
- **`core/panel.py`:** `FrameOverlayPanel` side dock UI with collapsible sections (**Aspect Ratio & Overlay**, **Saved Scenes**, **Cropped Export**, and **Log**), progress bar, state persistence, and header menu actions.
- **`core/scenes_store.py`:** `SavedSceneFrame` and `ScenesStore` for per-document/model scene storage, camera/viewport snapshot capture and restoration, and native scene synchronization.
- **`core/world.py`:** Lightweight accessors for the active scene and viewport (`active_scene(app)` and `active_viewport(app)`).
- **`tools/__init__.py`:** Registry (`ALL`) exposing available tool modules.
- **`tools/toggle_overlay.py`:** Toggles the viewport overlay visibility from the toolbar/command system.
- **`tools/export_frame.py`:** Validates dimensions, prompts for the output file path, suppresses the frame overlay and temporarily hides visible child widget overlays (along with active periodic timers on those widgets) during viewport capture, crops to the frame rectangle, optionally scales to target dimensions, and saves the image.
- **`i18n/*.json`:** Translation dictionaries keyed by English source strings.
- **`icons/*.svg`:** One theme-aware SVG per action (panel, overlay toggle, crop export), using `currentColor` for lines and `__ACCENT__` for the filled shapes (each icon keeps its own `fill-opacity`); both colours are replaced at paint time from `views.theme`.

## Installation & Setup

1. Copy or link the `igz_frame_overlay` folder into IngeTrazo's user plugins directory
   (**Extensions ▸ Open plugins folder** creates and opens it for you):
   - **Windows:** `%APPDATA%\ingetrazo\plugins\igz_frame_overlay`
   - **Linux / macOS:** `~/.local/share/ingetrazo/plugins/igz_frame_overlay`
     (honouring `$XDG_DATA_HOME` when it is set)
2. Ensure all files remain in their respective folders (`core/`, `i18n/`, `tools/`, `icons/`).
3. Start or restart **IngeTrazo**. The plugin registers its dock panel, menu actions, and toolbar automatically.

### Using the Panel & Toolbar

- **Show / Hide Panel:** Click **Show Panel** on the Frame Overlay toolbar (or open **Framing and Export…** from the menu) to toggle the side panel visibility.
- **Toggle Overlay:** Click **Toggle Overlay** on the toolbar, use the header menu (**More actions (⋮) → Toggle overlay**), or check **Show viewport overlay** inside **Aspect Ratio & Overlay**.
- **Set Aspect Ratio & Framing:** Choose a resolution from **Preset:** or enter custom **Dimensions:** (use **Swap width and height** to flip portrait/landscape). Choose **Fit mode:** (**Fit to viewport**, **Fill viewport**, or **Scale percentage**), adjust **Scale:** (when using percentage scaling), **Mask:** opacity, **Border:** color, **Show rule-of-thirds guides**, and **Show resolution on screen**.
- **Manage Saved Scenes:** Type a name in **Scene name** and click **Save** to store the current framing and camera/viewport snapshot. Select a scene in the list and click **Apply** (or double-click it) to restore it, **Delete** to remove selected scenes, or **Sync Scenes** to import scene names from IngeTrazo's native scenes.
- **Export Cropped Image:** Under **Cropped Export**, choose **PNG** or **JPG** in **Format:** and decide whether to check **Resize crop to exact dimensions**. Click **Export Crop** (in the panel or on the toolbar), pick a destination file, and inspect status messages in **Log** and the bottom progress bar.

## Configuration Options

### Export & Dimension Limits (`core/limits.py`)

| Constant | Default | Description |
| :--- | :--- | :--- |
| `MIN_WIDTH` / `MIN_HEIGHT` | `64` px | Minimum allowed width and height for export. |
| `MAX_WIDTH` / `MAX_HEIGHT` | `15360` px | Maximum allowed width and height for export. |
| `MAX_PIXELS` | `40_000_000` | Maximum allowed `width * height` pixel count per export. |

### Overlay & Panel Defaults (`core/overlay.py` & `core/panel.py`)

| Option | Default | Description |
| :--- | :--- | :--- |
| Overlay enabled | `True` | Controls whether the framing overlay is drawn in the viewport. |
| Dimensions | `1920 × 1080` | Initial target resolution (`Full HD (16:9)`). |
| Fit mode | `fit` | Frame placement mode (`fit`, `fill`, or `scale`). |
| Scale percentage | `85` % | Frame scale factor (`10`–`100` %) when `fit_mode` is `scale`. |
| Mask opacity | `140` | Outer mask alpha (`0`–`255`; `0` disables the darkened mask). |
| Border color | `#00d4ff` | Hex color for the frame border and guides. |
| Rule of thirds | `True` | Shows or hides the `3×3` composition grid inside the frame. |
| Resolution label | `True` | Shows or hides the resolution and aspect ratio badge. |
| Export format | `png` | Default image format (`png` or `jpg`). |
| Resize crop to exact dimensions | `True` | Scales the cropped viewport capture to the exact target `width × height`. |

### Persisted Settings (`QSettings`)

- **Toolbar state:** `plugins/igz_frame_overlay/toolbar_pos`, `plugins/igz_frame_overlay/toolbar_visible` and `plugins/igz_frame_overlay/toolbar_placed`. On load the plugin clears the saved area, re-adds the toolbar to the top and repacks it, because IngeTrazo sometimes re-lays toolbars outside the window rectangle; position and visibility changes made during the session are still saved.
- **Panel state:** Stored under `plugins/igz_frame_overlay/panel/*` (dimensions, fit mode, scale, mask, toggles, border color, export resize option, and section expand/collapse states).
- **Saved scenes:** Stored per model/document via `app.document_data` / `app.set_document_data` when supported, and/or under `plugins/igz_frame_overlay/saved_scenes_by_model/<model_key>`.
- **Last export directory:** Stored under `plugins/igz_frame_overlay/last_export_dir`.

## License

Copyright © 2026 Ezequiel M. Rezende.

This plugin is free software: you can redistribute it and/or modify it under
the terms of the **GNU General Public License, version 3 or later** — the same
licence as [IngeTrazo](https://github.com/ingelibre/ingetrazo). See
[LICENSE](LICENSE) for the full text.