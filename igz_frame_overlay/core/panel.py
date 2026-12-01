# ARQUIVO: core/panel.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — side panel widget."""

from __future__ import annotations

import time

import datetime as _dt

from PySide6.QtCore import Qt, Signal, QSettings, QTimer, QSize
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QPushButton, QToolButton, QLineEdit, QSpinBox, QComboBox,
    QCheckBox, QTextEdit, QMessageBox, QSizePolicy,
    QFrame, QMenu, QScrollArea, QListWidget, QListWidgetItem,
    QColorDialog, QAbstractItemView, QToolBar
)

from _igz_frame_overlay_core import tr, load_icon, DEFAULT_PRESETS
from _igz_frame_overlay_core.overlay import OverlayConfig

from _igz_frame_overlay_core.scenes_store import (
    ScenesStore,
    SavedSceneFrame,
    discover_native_scene_names,
    save_native_scene,
    apply_native_scene,
    sync_from_native_scenes,
)

_SETTINGS_PREFIX = "plugins/igz_frame_overlay/panel"

from pathlib import Path
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QApplication


def _is_light_theme(widget=None) -> bool:
    app = QApplication.instance()
    pal = widget.palette() if widget is not None else (app.palette() if app is not None else None)
    if pal is None:
        return False
    bg = pal.color(QPalette.Window)
    return bg.lightness() > 128


def resolve_icon(icon_name: str, window=None, base_dir: Path | None = None) -> QIcon:
    """Resolve <icon_name>_light or <icon_name> from icons folder or fallback."""
    candidates: list[str] = []
    suffix = "_light" if _is_light_theme(window) else ""
    if suffix:
        candidates.append(f"{icon_name}{suffix}")
    candidates.append(icon_name)

    search_roots: list[Path] = []
    if base_dir is not None:
        search_roots.extend([base_dir / "icons", base_dir])
    here = Path(__file__).resolve().parent
    search_roots.extend([
        here / "icons",
        here.parent / "icons",
        here.parent / "resources" / "icons",
    ])

    for stem in candidates:
        for root in search_roots:
            for ext in (".svg", ".png"):
                p = root / f"{stem}{ext}"
                if p.is_file():
                    icon = QIcon(str(p))
                    if not icon.isNull():
                        return icon

    return QIcon()


def toggle_panel(panel, window=None):
    target = None
    if panel is not None:
        parent = panel.parent()
        # Se o painel estiver dentro de um QDockWidget, alterna o dock
        if parent is not None and parent.metaObject().className() == "QDockWidget":
            target = parent
        else:
            target = panel
    if target is None:
        return
    if target.isVisible():
        target.hide()
    else:
        target.show()
        target.raise_()
        

def setup_frame_overlay_toolbar(toolbar: QToolBar, window, on_panel, on_toggle, on_export, base_dir: Path | None = None):
    toolbar.setIconSize(QSize(20, 20))
    toolbar.setToolButtonStyle(Qt.ToolButtonIconOnly)

    act_panel = QAction(resolve_icon("panel", window, base_dir), "Framing Panel", toolbar)
    act_panel.setToolTip("Open Framing and Export panel")
    act_panel.triggered.connect(on_panel)
    toolbar.addAction(act_panel)

    act_toggle = QAction(resolve_icon("toggle_overlay", window, base_dir), "Toggle Overlay", toolbar)
    act_toggle.setCheckable(True)
    act_toggle.setToolTip("Toggle viewport overlay")
    act_toggle.triggered.connect(on_toggle)
    toolbar.addAction(act_toggle)

    act_export = QAction(resolve_icon("export_crop", window, base_dir), "Export Crop", toolbar)
    act_export.setToolTip("Export cropped viewport")
    act_export.triggered.connect(on_export)
    toolbar.addAction(act_export)

    return {
        "panel": act_panel,
        "toggle_overlay": act_toggle,
        "export_crop": act_export,
    }


class _CollapsibleSection(QWidget):
    def __init__(self, title: str, parent=None, expanded: bool = True):
        super().__init__(parent)
        self._expanded = expanded
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

        self._toggle = QToolButton(self)
        self._toggle.setCheckable(True)
        self._toggle.setChecked(expanded)
        self._toggle.setArrowType(
            Qt.DownArrow if expanded else Qt.RightArrow)
        self._toggle.setAutoRaise(True)
        self._toggle.setText(title)
        self._toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._toggle.setMinimumWidth(0)
        self._toggle.setSizePolicy(
            QSizePolicy.Ignored, QSizePolicy.Fixed)
        self._toggle.clicked.connect(self._on_toggle)

        self._body = QWidget(self)
        self._body.setMinimumWidth(0)
        self._body.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(4, 4, 4, 4)
        self._body_layout.setSpacing(4)
        self._body.setVisible(expanded)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._toggle)
        outer.addWidget(self._body)

    def _on_toggle(self, checked: bool):
        self._expanded = checked
        self._body.setVisible(checked)
        self._toggle.setArrowType(
            Qt.DownArrow if checked else Qt.RightArrow)
        self._body.updateGeometry()
        self.updateGeometry()

    def body_layout(self) -> QVBoxLayout:
        return self._body_layout

    def is_expanded(self) -> bool:
        return self._expanded


class FrameOverlayPanel(QWidget):
    """Side panel for overlay proportions, saved scenes, and cropped export."""

    config_changed = Signal(object)
    export_requested = Signal(object)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._window = parent
        self._settings = QSettings()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(120)
        self._save_timer.timeout.connect(self._flush_state)
        self._store = ScenesStore(app, self._settings)
        self._block_signals = False
        self._saving_scene = False
        self._applying_scene = False
        self._last_save_time = 0.0
        self._active_scene_label = ""

        self.setObjectName("FrameOverlayPanel")
        self.setWindowTitle(tr("Framing and Export"))
        self.setMinimumWidth(200)
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

        self._build_ui()
        self._populate_scenes_list()
        if not self.ed_scene_name.text().strip():
            self.ed_scene_name.setText(self._store.next_default_name())
        self._wire_signals()
        self._restore_state()
        self._emit_config_changed()

        self.log_info(tr("Panel ready."))

    def on_document_changed(self):
        """Called by app.on_document_changed when tab or document changes."""
        if self._saving_scene:
            return
        self._store.load()
        self._populate_scenes_list()
        self.ed_scene_name.setText(self._store.next_default_name())
        self._emit_config_changed()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setMinimumWidth(0)
        self.scroll_area.setMinimumHeight(100)
        self.scroll_area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(self.scroll_area)
      
        content = QWidget(self.scroll_area)
        content.setMinimumWidth(0)
        self.scroll_area.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- Section: Aspect Ratio & Overlay ---------------------------
        sec_ratio = _CollapsibleSection(tr("Aspect Ratio & Overlay"), content)

        self.ck_overlay_enabled = QCheckBox(tr("Show viewport overlay"), content)
        self.ck_overlay_enabled.setChecked(True)
        sec_ratio.body_layout().addWidget(self.ck_overlay_enabled)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setContentsMargins(4, 4, 4, 4)
        form.setSpacing(6)

        self.cb_preset = QComboBox(content)
        self.cb_preset.addItem(tr("Custom"), None)
        for label, w, h, desc in DEFAULT_PRESETS:
            self.cb_preset.addItem(f"{tr(label)} — {desc}", (w, h))
        self.cb_preset.setCurrentIndex(1)
        self.cb_preset.setMinimumWidth(0)
        self.cb_preset.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(tr("Preset:"), self.cb_preset)

        dim_row = QHBoxLayout()
        dim_row.setSpacing(4)

        self.sp_width = QSpinBox(content)
        self.sp_width.setRange(64, 15360)
        self.sp_width.setValue(1920)
        self.sp_width.setSuffix(" px")
        self.sp_width.setMinimumWidth(0)
        self.sp_width.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        self.sp_height = QSpinBox(content)
        self.sp_height.setRange(64, 15360)
        self.sp_height.setValue(1080)
        self.sp_height.setSuffix(" px")
        self.sp_height.setMinimumWidth(0)
        self.sp_height.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        self.btn_swap = QToolButton(content)
        self.btn_swap.setText("⇄")
        self.btn_swap.setToolTip(tr("Swap width and height"))

        dim_row.addWidget(self.sp_width, 1)
        dim_row.addWidget(self.btn_swap)
        dim_row.addWidget(self.sp_height, 1)
        form.addRow(tr("Dimensions:"), dim_row)

        self.cb_fit = QComboBox(content)
        self.cb_fit.addItem(tr("Fit to viewport"), "fit")
        self.cb_fit.addItem(tr("Fill viewport"), "fill")
        self.cb_fit.addItem(tr("Scale percentage"), "scale")
        self.cb_fit.setMinimumWidth(0)
        self.cb_fit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(tr("Fit mode:"), self.cb_fit)

        self.sp_scale = QSpinBox(content)
        self.sp_scale.setRange(10, 100)
        self.sp_scale.setValue(85)
        self.sp_scale.setSuffix(" %")
        self.sp_scale.setEnabled(False)
        self.sp_scale.setMinimumWidth(0)
        self.sp_scale.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(tr("Scale:"), self.sp_scale)

        self.sp_mask = QSpinBox(content)
        self.sp_mask.setRange(0, 255)
        self.sp_mask.setValue(140)
        self.sp_mask.setMinimumWidth(0)
        self.sp_mask.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(tr("Mask:"), self.sp_mask)

        color_row = QHBoxLayout()
        self.btn_color = QPushButton(tr("Border color"), content)
        self.btn_color.setMinimumWidth(0)
        self._border_hex = "#00d4ff"
        color_row.addWidget(self.btn_color)
        form.addRow(tr("Border:"), color_row)

        sec_ratio.body_layout().addLayout(form)

        self.ck_thirds = QCheckBox(tr("Show rule-of-thirds guides"), content)
        self.ck_thirds.setChecked(True)
        sec_ratio.body_layout().addWidget(self.ck_thirds)

        self.ck_label = QCheckBox(tr("Show resolution on screen"), content)
        self.ck_label.setChecked(True)
        sec_ratio.body_layout().addWidget(self.ck_label)

        root.addWidget(sec_ratio)

        # --- Section: Saved Scenes -------------------------------------
        sec_scenes = _CollapsibleSection(tr("Saved Scenes"), content)

        name_row = QHBoxLayout()
        name_row.setSpacing(4)
        self.ed_scene_name = QLineEdit(content)
        self.ed_scene_name.setPlaceholderText(tr("Scene name (e.g. Front View)"))
        self.ed_scene_name.setClearButtonEnabled(True)
        self.ed_scene_name.setMinimumWidth(0)
        self.ed_scene_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        name_row.addWidget(self.ed_scene_name, 1)

        self.btn_save_scene = QPushButton(tr("Save"), content)
        self.btn_save_scene.setMinimumWidth(0)
        name_row.addWidget(self.btn_save_scene)
        sec_scenes.body_layout().addLayout(name_row)

        self.list_scenes = QListWidget(content)
        self.list_scenes.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list_scenes.setMinimumHeight(96)
        self.list_scenes.setMaximumHeight(160)
        self.list_scenes.setMinimumWidth(0)
        self.list_scenes.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sec_scenes.body_layout().addWidget(self.list_scenes)

        scene_btns = QHBoxLayout()
        scene_btns.setSpacing(4)
        self.btn_apply_scene = QPushButton(tr("Apply"), content)
        self.btn_apply_scene.setMinimumWidth(0)
        self.btn_remove_scene = QPushButton(tr("Delete"), content)
        self.btn_remove_scene.setMinimumWidth(0)
        self.btn_sync_native = QPushButton(tr("Sync Scenes"), content)
        self.btn_sync_native.setToolTip(
            tr("Import scene names from IngeTrazo's Scenes panel")
        )
        self.btn_sync_native.setMinimumWidth(0)
        scene_btns.addWidget(self.btn_apply_scene)
        scene_btns.addWidget(self.btn_remove_scene)
        scene_btns.addWidget(self.btn_sync_native)
        sec_scenes.body_layout().addLayout(scene_btns)

        root.addWidget(sec_scenes)

        # --- Section: Export -------------------------------------------
        sec_export = _CollapsibleSection(tr("Cropped Export"), content)
        form_exp = QFormLayout()
        form_exp.setLabelAlignment(Qt.AlignRight)
        form_exp.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_exp.setContentsMargins(4, 4, 4, 4)
        form_exp.setSpacing(6)

        self.cb_format = QComboBox(content)
        self.cb_format.addItem("PNG", "png")
        self.cb_format.addItem("JPG", "jpg")
        self.cb_format.setMinimumWidth(0)
        self.cb_format.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_exp.addRow(tr("Format:"), self.cb_format)

        self.ck_scale_target = QCheckBox(
            tr("Resize crop to exact dimensions"), content
        )
        self.ck_scale_target.setChecked(True)
        form_exp.addRow("", self.ck_scale_target)

        sec_export.body_layout().addLayout(form_exp)

        self.btn_export = QPushButton(
            load_icon("panel", self._window), tr("Export Crop"), content
        )
        self.btn_export.setDefault(True)
        self.btn_export.setMinimumWidth(0)
        self.btn_export.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
        sec_export.body_layout().addWidget(self.btn_export)

        root.addWidget(sec_export)

        # --- Section: Log ----------------------------------------------
        sec_log = _CollapsibleSection(tr("Log"), content, expanded=False)
        self.txt_log = QTextEdit(content)
        self.txt_log.setReadOnly(True)
        self.txt_log.setMinimumHeight(64)
        self.txt_log.setMaximumHeight(130)
        self.txt_log.setMinimumWidth(0)
        self.txt_log.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sec_log.body_layout().addWidget(self.txt_log)

        row_log = QHBoxLayout()
        row_log.addStretch(1)
        self.btn_limpar_log = QPushButton(tr("Clear log"), content)
        self.btn_limpar_log.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        row_log.addWidget(self.btn_limpar_log)
        sec_log.body_layout().addLayout(row_log)

        root.addWidget(sec_log)

        root.addStretch(1)

        self._sections = {
            "ratio": sec_ratio,
            "scenes": sec_scenes,
            "export": sec_export,
            "log": sec_log,
        }

    def _build_header_menu(self, parent):
        menu = QMenu(parent)

        act_toggle = QAction(tr("Toggle overlay"), menu)
        act_toggle.triggered.connect(self.toggle_overlay)
        menu.addAction(act_toggle)

        act_restore = QAction(tr("Restore defaults"), menu)
        act_restore.triggered.connect(self._restore_defaults)
        menu.addAction(act_restore)

        menu.addSeparator()

        act_help = QAction(tr("About this panel…"), menu)
        act_help.triggered.connect(self._show_about)
        menu.addAction(act_help)

        return menu

    def _wire_signals(self):
        self.ck_overlay_enabled.toggled.connect(self._on_any_param_changed)
        self.cb_preset.currentIndexChanged.connect(self._on_preset_changed)
        self.sp_width.valueChanged.connect(self._on_manual_dim_changed)
        self.sp_height.valueChanged.connect(self._on_manual_dim_changed)
        self.btn_swap.clicked.connect(self._on_swap_dimensions)
        self.cb_fit.currentIndexChanged.connect(self._on_fit_changed)
        self.sp_scale.valueChanged.connect(self._on_any_param_changed)
        self.sp_mask.valueChanged.connect(self._on_any_param_changed)
        self.btn_color.clicked.connect(self._on_pick_color)
        self.ck_thirds.toggled.connect(self._on_any_param_changed)
        self.ck_label.toggled.connect(self._on_any_param_changed)

        self.btn_save_scene.clicked.connect(self._on_save_scene)
        self.btn_apply_scene.clicked.connect(self._on_apply_selected_scene)
        self.btn_remove_scene.clicked.connect(self._on_remove_selected_scene)
        self.btn_sync_native.clicked.connect(self._on_sync_native_scenes)
        self.list_scenes.itemDoubleClicked.connect(
            lambda _item: QTimer.singleShot(0, self._on_apply_selected_scene)
        )
        self.list_scenes.currentRowChanged.connect(self._on_scene_row_changed)

        self.btn_export.clicked.connect(self._on_export_clicked)
        self.btn_limpar_log.clicked.connect(self.txt_log.clear)

        for _key, sec in self._sections.items():
            sec._toggle.clicked.connect(lambda _c=False: self._save_state())

    def toggle_overlay(self):
        self.ck_overlay_enabled.setChecked(not self.ck_overlay_enabled.isChecked())

    def overlay_config(self) -> OverlayConfig:
        return OverlayConfig(
            enabled=self.ck_overlay_enabled.isChecked(),
            width=int(self.sp_width.value()),
            height=int(self.sp_height.value()),
            fit_mode=str(self.cb_fit.currentData() or "fit"),
            scale_pct=int(self.sp_scale.value()),
            mask_opacity=int(self.sp_mask.value()),
            show_thirds=self.ck_thirds.isChecked(),
            show_label=self.ck_label.isChecked(),
            border_hex=self._border_hex,
            scene_name=self._active_scene_label,
        )

    def log(self, level: str, message: str):
        colors = {
            "info": "#6aa9ff",
            "ok": "#3fbf72",
            "warn": "#d9a441",
            "error": "#d9534f",
        }
        stamp = _dt.datetime.now().strftime("%H:%M:%S")
        color = colors.get(level, colors["info"])
        self.txt_log.append(
            f'<span style="color:#888">[{stamp}]</span> '
            f'<span style="color:{color}">[{level}]</span> {message}'
        )

    def log_info(self, msg):
        self.log("info", msg)

    def log_ok(self, msg):
        self.log("ok", msg)

    def log_warn(self, msg):
        self.log("warn", msg)

    def log_error(self, msg):
        self.log("error", msg)

    def _emit_config_changed(self):
        cfg = self.overlay_config()
        self._save_state()
        self.config_changed.emit(cfg)

    def _on_any_param_changed(self):
        if self._block_signals:
            return
        self._emit_config_changed()

    def _on_fit_changed(self):
        if self._block_signals:
            return
        mode = self.cb_fit.currentData()
        self.sp_scale.setEnabled(mode == "scale")
        self._emit_config_changed()

    def _on_preset_changed(self):
        if self._block_signals:
            return
        data = self.cb_preset.currentData()
        if isinstance(data, tuple) and len(data) == 2:
            self._block_signals = True
            try:
                self.sp_width.setValue(int(data[0]))
                self.sp_height.setValue(int(data[1]))
            finally:
                self._block_signals = False
            self._active_scene_label = ""
            self.log_info(
                tr("Preset applied: {w}x{h}.").format(w=data[0], h=data[1])
            )
        self._emit_config_changed()

    def _on_manual_dim_changed(self):
        if self._block_signals:
            return
        self._block_signals = True
        try:
            idx_custom = self.cb_preset.findData(None)
            if idx_custom >= 0:
                self.cb_preset.setCurrentIndex(idx_custom)
        finally:
            self._block_signals = False
        self._active_scene_label = ""
        self._emit_config_changed()

    def _on_swap_dimensions(self):
        w = self.sp_width.value()
        h = self.sp_height.value()
        self._block_signals = True
        try:
            self.sp_width.setValue(h)
            self.sp_height.setValue(w)
            idx_custom = self.cb_preset.findData(None)
            if idx_custom >= 0:
                self.cb_preset.setCurrentIndex(idx_custom)
        finally:
            self._block_signals = False
        self._emit_config_changed()

    def _on_pick_color(self):
        chosen = QColorDialog.getColor(
            QColor(self._border_hex), self._window, tr("Overlay border color")
        )
        if chosen.isValid():
            self._border_hex = chosen.name()
            self._emit_config_changed()

    def _populate_scenes_list(self, select_row: int = -1):
        self.list_scenes.blockSignals(True)
        try:
            self.list_scenes.clear()
            for sc in self._store.all():
                item = QListWidgetItem(f"{sc.name}  ({sc.width}x{sc.height})")
                self.list_scenes.addItem(item)
            if 0 <= select_row < self.list_scenes.count():
                self.list_scenes.setCurrentRow(select_row)
            else:
                self.list_scenes.setCurrentRow(-1)
                self.list_scenes.clearSelection()
        finally:
            self.list_scenes.blockSignals(False)

    def _on_scene_row_changed(self, row: int):
        sc = self._store.get(row)
        if sc is not None and not self.ed_scene_name.text().strip():
            self.ed_scene_name.setText(sc.name)

    def _on_save_scene(self):
        now = time.monotonic()
        if self._saving_scene or (now - self._last_save_time) < 0.35:
            return

        name = self.ed_scene_name.text().strip()
        if not name:
            name = self._store.next_default_name()

        self._saving_scene = True
        try:
            native_name = name
            snapshot = None
            try:
                native_name, snapshot = save_native_scene(self._app, name)
            except Exception as exc:
                self.log_warn(
                    tr("Native scene hook warning: {err}").format(err=exc)
                )

            sc = SavedSceneFrame(
                name=name,
                width=int(self.sp_width.value()),
                height=int(self.sp_height.value()),
                fit_mode=str(self.cb_fit.currentData() or "fit"),
                scale_pct=int(self.sp_scale.value()),
                mask_opacity=int(self.sp_mask.value()),
                show_thirds=self.ck_thirds.isChecked(),
                border_hex=self._border_hex,
                native_ref_name=native_name or name,
                scene_snapshot=snapshot,
            )
            replace_idx = self._store.find_index_by_name(name)
            row = self._store.upsert(sc, replace_index=replace_idx)
            self._active_scene_label = sc.name
            self._populate_scenes_list(select_row=row)
            self.ed_scene_name.setText(self._store.next_default_name())
            self._emit_config_changed()
            self.log_ok(
                tr("Saved scene '{n}' ({w}x{h}).").format(
                    n=sc.name, w=sc.width, h=sc.height
                )
            )
        except Exception as exc:
            self.log_error(
                tr("Failed to save scene: {err}").format(err=exc)
            )
        finally:
            self._last_save_time = time.monotonic()
            self._saving_scene = False

    def _on_apply_selected_scene(self):
        if self._applying_scene:
            return
        row = self.list_scenes.currentRow()
        sc = self._store.get(row)
        if sc is None:
            self.log_warn(tr("Select a scene in the list."))
            return

        self._applying_scene = True
        try:
            self._block_signals = True
            try:
                self.ed_scene_name.setText(sc.name)
                self.sp_width.setValue(sc.width)
                self.sp_height.setValue(sc.height)
                idx_fit = self.cb_fit.findData(sc.fit_mode)
                if idx_fit >= 0:
                    self.cb_fit.setCurrentIndex(idx_fit)
                self.sp_scale.setValue(sc.scale_pct)
                self.sp_scale.setEnabled(sc.fit_mode == "scale")
                self.sp_mask.setValue(sc.mask_opacity)
                self.ck_thirds.setChecked(sc.show_thirds)
                self._border_hex = sc.border_hex
                self.ck_overlay_enabled.setChecked(True)
            finally:
                self._block_signals = False

            self._active_scene_label = sc.name
            apply_native_scene(self._app, sc)
            self._emit_config_changed()
            self.log_info(
                tr("Applied scene '{n}' ({w}x{h}).").format(
                    n=sc.name, w=sc.width, h=sc.height
                )
            )
        finally:
            self._applying_scene = False
        
    def _on_export_clicked(self):
        row = self.list_scenes.currentRow()
        selected_scene = self._store.get(row)
        scene_name = (
            selected_scene.name
            if selected_scene is not None
            else (self._active_scene_label or self.ed_scene_name.text().strip() or "Scene_1")
        )
        payload = {
            "config": self.overlay_config(),
            "format": str(self.cb_format.currentData() or "png"),
            "scale_to_target": self.ck_scale_target.isChecked(),
            "scene_name": scene_name,
        }
        self.export_requested.emit(payload)
        
    def _on_remove_selected_scene(self):
        selected_rows = sorted(
            {idx.row() for idx in self.list_scenes.selectedIndexes() if idx.row() >= 0},
            reverse=True,
        )
        if not selected_rows:
            self.log_warn(tr("No scene selected to delete."))
            return

        removed_names = []
        for r in selected_rows:
            sc = self._store.get(r)
            if sc is not None:
                removed_names.append(sc.name)
                self._store.remove(r)

        next_row = min(selected_rows[-1], self.list_scenes.count() - 1) if self.list_scenes.count() else -1
        self._populate_scenes_list(select_row=next_row)
        current_typed = self.ed_scene_name.text().strip().lower()
        removed_lower = {n.strip().lower() for n in removed_names}
        if not current_typed or current_typed in removed_lower:
            self.ed_scene_name.setText(self._store.next_default_name())

        if len(removed_names) == 1:
            self.log_warn(tr("Removed scene '{n}'.").format(n=removed_names[0]))
        elif len(removed_names) > 1:
            self.log_warn(tr("Removed {n} scenes.").format(n=len(removed_names)))

    def _on_sync_native_scenes(self):
        found = discover_native_scene_names(self._app)
        if not found:
            self.log_warn(
                tr("No native scenes found automatically; save or add scenes manually.")
            )
            return

        added = sync_from_native_scenes(self._store, self._app)
        self._populate_scenes_list()
        self.ed_scene_name.setText(self._store.next_default_name())
        self.log_ok(
            tr("Sync complete: {n} new scene(s) added.").format(n=added)
        )
        
        
    def _restore_defaults(self):
        self._block_signals = True
        try:
            self.ck_overlay_enabled.setChecked(True)
            self.cb_preset.setCurrentIndex(1)
            self.sp_width.setValue(1920)
            self.sp_height.setValue(1080)
            self.cb_fit.setCurrentIndex(0)
            self.sp_scale.setValue(85)
            self.sp_scale.setEnabled(False)
            self.sp_mask.setValue(140)
            self.ck_thirds.setChecked(True)
            self.ck_label.setChecked(True)
            self._border_hex = "#00d4ff"
            self._active_scene_label = ""
        finally:
            self._block_signals = False
        self._emit_config_changed()
        self.log_info(tr("Defaults restored."))

    def _show_about(self):
        QMessageBox.information(
            self._window,
            tr("Framing and Export"),
            tr(
                "Aspect/resolution overlay, saved scenes list, and "
                "cropped viewport export for IngeTrazo."
            ),
        )

    def _restore_state(self):
        s = self._settings
        self._block_signals = True
        try:
            self.ck_overlay_enabled.setChecked(
                s.value(f"{_SETTINGS_PREFIX}/enabled", True, type=bool)
            )
            self.sp_width.setValue(
                s.value(f"{_SETTINGS_PREFIX}/width", 1920, type=int)
            )
            self.sp_height.setValue(
                s.value(f"{_SETTINGS_PREFIX}/height", 1080, type=int)
            )
            fit_idx = s.value(f"{_SETTINGS_PREFIX}/fit_idx", 0, type=int)
            if 0 <= fit_idx < self.cb_fit.count():
                self.cb_fit.setCurrentIndex(fit_idx)
            self.sp_scale.setValue(
                s.value(f"{_SETTINGS_PREFIX}/scale", 85, type=int)
            )
            self.sp_scale.setEnabled(self.cb_fit.currentData() == "scale")
            self.sp_mask.setValue(
                s.value(f"{_SETTINGS_PREFIX}/mask", 140, type=int)
            )
            self.ck_thirds.setChecked(
                s.value(f"{_SETTINGS_PREFIX}/thirds", True, type=bool)
            )
            self.ck_label.setChecked(
                s.value(f"{_SETTINGS_PREFIX}/label", True, type=bool)
            )
            self._border_hex = s.value(
                f"{_SETTINGS_PREFIX}/border_hex", "#00d4ff", type=str
            )
            self.ck_scale_target.setChecked(
                s.value(f"{_SETTINGS_PREFIX}/scale_target", True, type=bool)
            )
            for key, sec in self._sections.items():
                default_expanded = False if key == "log" else True
                expanded = s.value(
                    f"{_SETTINGS_PREFIX}/sec_{key}_expanded",
                    default_expanded,
                    type=bool,
                )
                if expanded != sec.is_expanded():
                    sec._toggle.setChecked(expanded)
                    sec._on_toggle(expanded)
        finally:
            self._block_signals = False

    def _save_state(self):
        if not hasattr(self, "_save_timer"):
            self._flush_state()
            return
        if not self._save_timer.isActive():
            self._save_timer.start()

    def _flush_state(self):
        s = self._settings
        s.setValue(f"{_SETTINGS_PREFIX}/enabled", self.ck_overlay_enabled.isChecked())
        s.setValue(f"{_SETTINGS_PREFIX}/width", self.sp_width.value())
        s.setValue(f"{_SETTINGS_PREFIX}/height", self.sp_height.value())
        s.setValue(f"{_SETTINGS_PREFIX}/fit_idx", self.cb_fit.currentIndex())
        s.setValue(f"{_SETTINGS_PREFIX}/scale", self.sp_scale.value())
        s.setValue(f"{_SETTINGS_PREFIX}/mask", self.sp_mask.value())
        s.setValue(f"{_SETTINGS_PREFIX}/thirds", self.ck_thirds.isChecked())
        s.setValue(f"{_SETTINGS_PREFIX}/label", self.ck_label.isChecked())
        s.setValue(f"{_SETTINGS_PREFIX}/border_hex", self._border_hex)
        s.setValue(f"{_SETTINGS_PREFIX}/scale_target", self.ck_scale_target.isChecked())
        for key, sec in self._sections.items():
            s.setValue(
                f"{_SETTINGS_PREFIX}/sec_{key}_expanded",
                sec.is_expanded(),
            )


def make_panel(app, window):
    """Return the panel QWidget for app.add_panel()."""
    return FrameOverlayPanel(app, window)