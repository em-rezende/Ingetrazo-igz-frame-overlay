# ARQUIVO: core/scenes_store.py
# SPDX-License-Identifier: GPL-3.0-or-later
"""Frame Overlay — saved scenes per model with safe camera/viewport restore and safe .igz saving."""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, asdict, field
from typing import Any, Iterable, List, Optional

from PySide6.QtCore import QSettings

_SCENES_SETTINGS_PREFIX = "plugins/igz_frame_overlay/saved_scenes_by_model"

_PROJECTION_ATTRS = (
    "perspective",
    "two_point",
    "projection",
    "projection_mode",
    "proj_mode",
    "camera_mode",
    "view_mode",
    "ortho",
    "is_ortho",
    "orthographic",
    "isometric",
    "iso",
)

_STYLE_ATTRS = (
    "view_style",
    "plano_style",
    "style_override",
    "active_style",
    "current_style",
    "style",
    "render_style",
    "display_style",
    "presentation_style",
    "shading_mode",
    "display_mode",
    "render_mode",
    "visual_style",
    "face_style",
    "edge_style",
    "color_mode",
    "preset",
    "render_preset",
)

_SHADOW_ATTRS = (
    "shadows",
    "shadow_enabled",
    "shadows_enabled",
    "cast_shadows",
    "enable_shadows",
    "sun_shadows",
    "show_shadows",
)


@dataclass
class SavedSceneFrame:
    name: str
    width: int = 1920
    height: int = 1080
    fit_mode: str = "fit"
    scale_pct: int = 85
    mask_opacity: int = 140
    show_thirds: bool = True
    border_hex: str = "#00d4ff"
    native_ref_name: str = ""
    scene_snapshot: Optional[dict] = field(default=None)


def sanitize_filename_part(name: str, fallback: str = "Scene") -> str:
    """Convert a scene name into a safe filename token (e.g. 'Scene 1' -> 'Scene_1')."""
    cleaned = re.sub(r"[^\w\-]+", "_", (name or "").strip(), flags=re.UNICODE)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or fallback


def _extract_json_safe(value: Any, depth: int = 0) -> Any:
    """Convert values to JSON-safe primitives/containers; drop callables and non-serializable objects."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if callable(value) or depth > 6:
        return None
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            conv = _extract_json_safe(item, depth + 1)
            if conv is not None or item is None:
                out.append(conv)
        return out
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if callable(v):
                continue
            conv = _extract_json_safe(v, depth + 1)
            if conv is not None or v is None:
                out[str(k)] = conv
        return out
    if all(hasattr(value, axis) for axis in ("x", "y", "z")):
        try:
            ax = getattr(value, "x")
            ay = getattr(value, "y")
            az = getattr(value, "z")
            if not any(callable(c) for c in (ax, ay, az)):
                return [float(ax), float(ay), float(az)]
        except Exception:
            return None
    return None


def _resolve_vp_and_scene(app) -> tuple[Any, Any]:
    """Resolve Viewport and Scene objects safely across app, window, and top-level widgets."""
    vp = getattr(app, "viewport", None)
    sc = getattr(app, "scene", None)

    win = getattr(app, "window", None)
    if win is None and callable(getattr(app, "activeWindow", None)):
        try:
            win = app.activeWindow()
        except Exception:
            win = None

    if vp is None and win is not None:
        vp = getattr(win, "viewport", None) or getattr(win, "_viewport", None)
    if sc is None and win is not None:
        sc = getattr(win, "scene", None)

    if vp is None and callable(getattr(app, "topLevelWidgets", None)):
        try:
            for w in app.topLevelWidgets():
                cand_vp = getattr(w, "viewport", None) or getattr(w, "_viewport", None)
                if cand_vp is not None:
                    vp = cand_vp
                    if sc is None:
                        sc = getattr(w, "scene", None)
                    break
        except Exception:
            pass

    if sc is None and vp is not None:
        sc = getattr(vp, "scene", None)

    return vp, sc


def _is_valid_native_view_obj(obj: Any) -> bool:
    """Return True only when obj is a non-dict object exposing a callable to_dict()."""
    if obj is None or isinstance(obj, (bool, int, float, str, dict, list, tuple)):
        return False
    return callable(getattr(obj, "to_dict", None))


def _get_saved_views_container(scene: Any) -> Optional[list]:
    if scene is None:
        return None
    for attr in ("saved_views", "scenes", "saved_scenes"):
        container = getattr(scene, attr, None)
        if isinstance(container, list):
            return container
    return None


def _sanitize_native_views_container(scene: Any) -> None:
    """Remove raw dicts, bools, or invalid objects from saved_views so .igz saving never breaks."""
    views = _get_saved_views_container(scene)
    if not isinstance(views, list):
        return
    cleaned = [v for v in views if _is_valid_native_view_obj(v)]
    if len(cleaned) != len(views):
        views[:] = cleaned


def _view_name(view_obj: Any) -> str:
    if isinstance(view_obj, str):
        return view_obj.strip()
    if isinstance(view_obj, dict):
        return str(view_obj.get("name") or view_obj.get("title") or "").strip()
    if not _is_valid_native_view_obj(view_obj) and not hasattr(view_obj, "name"):
        return ""
    for attr in ("name", "title", "label"):
        val = getattr(view_obj, attr, None)
        if isinstance(val, str) and val.strip():
            return val.strip()
    if callable(getattr(view_obj, "to_dict", None)):
        try:
            d = view_obj.to_dict()
            if isinstance(d, dict):
                return str(d.get("name") or d.get("title") or "").strip()
        except Exception:
            pass
    return ""


def _find_matching_saved_view(scene: Any, target_name: str) -> Any:
    """Find a native SavedView matching target_name (case-insensitive)."""
    views = _get_saved_views_container(scene)
    if not views or not target_name:
        return None
    wanted = target_name.strip().lower()
    for v in views:
        if _is_valid_native_view_obj(v) and _view_name(v).lower() == wanted:
            return v
    return None


def _saved_view_to_snapshot(view_obj: Any) -> dict[str, Any]:
    """Extract camera, projection, style, and shadows from a native SavedView."""
    if not _is_valid_native_view_obj(view_obj):
        return {}
    try:
        raw = view_obj.to_dict()
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}

    snap: dict[str, Any] = {}
    cam: dict[str, Any] = {}
    for k in ("target", "distance", "yaw", "pitch", "fov_deg", "perspective", "two_point"):
        if k in raw:
            val = _extract_json_safe(raw[k])
            if val is not None:
                cam[k] = val
    if cam:
        snap["camera"] = cam
        if "perspective" in cam and isinstance(cam["perspective"], bool):
            snap["vp_perspective"] = cam["perspective"]
            snap["cam_perspective"] = cam["perspective"]

    if isinstance(raw.get("style"), dict):
        snap["native_style"] = _extract_json_safe(raw["style"])
    if isinstance(raw.get("shadows"), dict):
        sh = _extract_json_safe(raw["shadows"])
        if isinstance(sh, dict):
            snap["native_shadows"] = sh
            if "enabled" in sh and isinstance(sh["enabled"], bool):
                snap["vp_shadows"] = sh["enabled"]

    return _extract_json_safe(snap) or {}


def _extract_camera_dict(cam: Any) -> dict[str, Any]:
    """Extract serializable camera attributes (OrbitCamera and generic cameras)."""
    if cam is None:
        return {}
    data: dict[str, Any] = {"class_name": type(cam).__name__}

    for attr in (
        "eye",
        "position",
        "pos",
        "location",
        "target",
        "center",
        "look_at",
        "up",
        "forward",
        "right",
    ):
        if hasattr(cam, attr):
            raw = getattr(cam, attr)
            if not callable(raw):
                vec = _extract_json_safe(raw)
                if isinstance(vec, list) and len(vec) >= 2:
                    data[attr] = vec

    for attr in (
        "fov",
        "fov_deg",
        "field_of_view",
        "distance",
        "dist",
        "zoom",
        "yaw",
        "pitch",
        "azimuth",
        "elevation",
        "ortho_scale",
        "near",
        "far",
    ):
        if hasattr(cam, attr):
            val = getattr(cam, attr)
            if not callable(val) and isinstance(val, (int, float)) and not isinstance(val, bool):
                data[attr] = float(val)

    for attr in ("perspective", "two_point", "ortho", "is_ortho"):
        if hasattr(cam, attr):
            val = getattr(cam, attr)
            if not callable(val) and isinstance(val, bool):
                data[attr] = val

    return data


def _serialize_style_or_attr(raw_val: Any) -> Any:
    """Convert style/shadow/projection values into JSON-safe structures."""
    if callable(raw_val):
        return None
    if raw_val is None or isinstance(raw_val, (bool, int, float, str)):
        return raw_val
    if isinstance(raw_val, (list, tuple, dict)):
        return _extract_json_safe(raw_val)

    if callable(getattr(raw_val, "to_dict", None)):
        try:
            d = _extract_json_safe(raw_val.to_dict())
            if isinstance(d, dict) and d:
                d.setdefault("__type__", type(raw_val).__name__)
                return d
        except Exception:
            pass

    nested: dict[str, Any] = {}
    for sub in (
        "name",
        "id",
        "key",
        "mode",
        "title",
        "label",
        "value",
        "index",
        "enabled",
        "active",
        "face_mode",
        "edges",
        "profiles",
        "back_edges",
    ):
        if hasattr(raw_val, sub):
            sub_attr = getattr(raw_val, sub)
            if not callable(sub_attr):
                sv = _extract_json_safe(sub_attr)
                if sv is not None:
                    nested[sub] = sv

    if not nested and hasattr(raw_val, "__dict__") and isinstance(raw_val.__dict__, dict):
        for k, v in raw_val.__dict__.items():
            if str(k).startswith("_") or callable(v):
                continue
            sv = _extract_json_safe(v)
            if sv is not None:
                nested[str(k)] = sv

    if nested:
        nested.setdefault("__type__", type(raw_val).__name__)
        return nested

    enum_val = getattr(raw_val, "value", None)
    if not callable(enum_val) and isinstance(enum_val, (bool, int, float, str)):
        return enum_val
    enum_name = getattr(raw_val, "name", None)
    if not callable(enum_name) and isinstance(enum_name, str) and enum_name:
        return enum_name
    return None


def _capture_named_attrs(obj: Any, attr_names: tuple[str, ...], prefix: str) -> dict[str, Any]:
    """Capture JSON-safe attributes from an object under a prefixed key."""
    captured: dict[str, Any] = {}
    if obj is None:
        return captured
    for attr in attr_names:
        if hasattr(obj, attr):
            try:
                raw_val = getattr(obj, attr)
                if callable(raw_val):
                    continue
                val = _serialize_style_or_attr(raw_val)
                if val is not None or raw_val is None:
                    captured[f"{prefix}{attr}"] = val
            except Exception:
                pass
    return captured


def _capture_scene_state(app) -> dict[str, Any]:
    """Capture JSON-safe camera, projection, style, and shadows state."""
    vp, scene = _resolve_vp_and_scene(app)
    state: dict[str, Any] = {}

    if vp is not None:
        cam = getattr(vp, "camera", None)
        if cam is not None:
            cam_dict = _extract_camera_dict(cam)
            if len(cam_dict) > 1:
                state["camera"] = cam_dict
            state.update(_capture_named_attrs(cam, _PROJECTION_ATTRS, "cam_"))

        state.update(_capture_named_attrs(vp, _PROJECTION_ATTRS, "vp_"))
        state.update(_capture_named_attrs(vp, _STYLE_ATTRS, "vp_"))
        state.update(_capture_named_attrs(vp, _SHADOW_ATTRS, "vp_"))

        for attr in ("fov", "fov_deg", "zoom"):
            if hasattr(vp, attr) and not callable(getattr(vp, attr)):
                safe_val = _extract_json_safe(getattr(vp, attr))
                if safe_val is not None:
                    state[f"vp_{attr}"] = safe_val

    if scene is not None:
        views = _get_saved_views_container(scene)
        if views:
            for v in reversed(views):
                if _is_valid_native_view_obj(v):
                    try:
                        d = v.to_dict()
                        if isinstance(d, dict):
                            if isinstance(d.get("style"), dict):
                                state.setdefault("native_style", _extract_json_safe(d["style"]))
                            if isinstance(d.get("shadows"), dict):
                                state.setdefault("native_shadows", _extract_json_safe(d["shadows"]))
                        break
                    except Exception:
                        pass

    return _extract_json_safe(state) or {}


def save_native_scene(app, name: str) -> tuple[str, Optional[dict]]:
    """Capture scene snapshot for the plugin and keep scene.saved_views sanitized."""
    _, scene = _resolve_vp_and_scene(app)
    _sanitize_native_views_container(scene)
    snapshot = _capture_scene_state(app)
    return name, snapshot


def _apply_camera_dict_to_object(cam: Any, cam_data: dict[str, Any]) -> bool:
    """Apply saved camera vectors and scalars onto cam (e.g. OrbitCamera)."""
    if cam is None or not isinstance(cam_data, dict):
        return False
    applied = False
    for key, val in cam_data.items():
        if key == "class_name" or not hasattr(cam, key):
            continue
        try:
            cur = getattr(cam, key)
            if callable(cur) or isinstance(cur, bool):
                continue
            if isinstance(val, list):
                if isinstance(cur, list):
                    setattr(cam, key, [float(x) for x in val])
                    applied = True
                elif isinstance(cur, tuple):
                    setattr(cam, key, tuple(float(x) for x in val))
                    applied = True
                elif hasattr(cur, "x") and hasattr(cur, "y") and len(val) >= 2:
                    if not callable(getattr(cur, "x")) and not callable(getattr(cur, "y")):
                        cur.x = float(val[0])
                        cur.y = float(val[1])
                        if hasattr(cur, "z") and len(val) >= 3 and not callable(getattr(cur, "z")):
                            cur.z = float(val[2])
                        applied = True
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                setattr(cam, key, float(val))
                applied = True
        except Exception:
            pass

    for m_name in ("update", "recompute", "invalidate", "notify_changed"):
        fn = getattr(cam, m_name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    return applied


def _apply_named_attrs_safe(
    owners: list[Any],
    source: dict[str, Any],
    attr_names: tuple[str, ...],
    prefixes: tuple[str, ...],
) -> bool:
    """Apply captured attributes only onto existing non-callable attributes without replacing objects."""
    applied = False
    if not isinstance(source, dict):
        return False

    for attr in attr_names:
        found_key = None
        for pfx in prefixes:
            key = f"{pfx}{attr}"
            if key in source:
                found_key = key
                break
        if found_key is None and attr in source:
            found_key = attr
        if found_key is None:
            continue

        val = source[found_key]

        for owner in owners:
            if owner is None or not hasattr(owner, attr):
                continue
            try:
                cur = getattr(owner, attr)
                if callable(cur):
                    continue
                if isinstance(val, dict) and cur is not None and not isinstance(cur, dict):
                    for sub_k, sub_v in val.items():
                        if sub_k == "__type__" or not hasattr(cur, sub_k):
                            continue
                        sub_cur = getattr(cur, sub_k)
                        if callable(sub_cur):
                            continue
                        try:
                            setattr(cur, sub_k, sub_v)
                            applied = True
                        except Exception:
                            pass
                elif isinstance(val, (bool, int, float, str)):
                    if isinstance(cur, bool) and isinstance(val, bool):
                        setattr(owner, attr, val)
                        applied = True
                    elif isinstance(cur, (int, float)) and not isinstance(cur, bool) and isinstance(val, (int, float)) and not isinstance(val, bool):
                        setattr(owner, attr, float(val) if isinstance(cur, float) else int(val))
                        applied = True
                    elif isinstance(cur, str) and isinstance(val, str):
                        setattr(owner, attr, val)
                        applied = True
            except Exception:
                pass

    return applied


def apply_native_scene(app, scene_frame: SavedSceneFrame) -> bool:
    """Restore camera, projection, style, and shadows safely without mutating native scene schema."""
    vp, scene = _resolve_vp_and_scene(app)
    _sanitize_native_views_container(scene)

    snap: dict[str, Any] = {}
    if isinstance(scene_frame.scene_snapshot, dict):
        snap.update(copy.deepcopy(scene_frame.scene_snapshot))

    ref_name = (scene_frame.native_ref_name or scene_frame.name or "").strip()
    matched_view = _find_matching_saved_view(scene, ref_name) or _find_matching_saved_view(
        scene, scene_frame.name
    )
    if _is_valid_native_view_obj(matched_view):
        native_snap = _saved_view_to_snapshot(matched_view)
        for k, v in native_snap.items():
            if k not in snap or snap[k] is None:
                snap[k] = v
            elif k == "camera" and isinstance(snap[k], dict) and isinstance(v, dict):
                for ck, cv in v.items():
                    snap[k].setdefault(ck, cv)

    if not snap:
        return False

    activated = False
    cam = getattr(vp, "camera", None) if vp is not None else None
    # Aplica apenas em viewport e câmera (nunca em scene para não corromper serialização .igz)
    owners_vp_cam = [vp, cam]

    cam_data = snap.get("camera")
    if isinstance(cam_data, dict) and _apply_camera_dict_to_object(cam, cam_data):
        activated = True

    if _apply_named_attrs_safe(owners_vp_cam, snap, _PROJECTION_ATTRS, ("cam_", "vp_")):
        activated = True
    if _apply_named_attrs_safe(owners_vp_cam, snap, _STYLE_ATTRS, ("vp_",)):
        activated = True
    if _apply_named_attrs_safe(owners_vp_cam, snap, _SHADOW_ATTRS, ("vp_",)):
        activated = True

    if vp is not None:
        for attr in ("fov", "fov_deg", "zoom"):
            k = f"vp_{attr}"
            if k in snap and hasattr(vp, attr) and not callable(getattr(vp, attr)):
                try:
                    cur = getattr(vp, attr)
                    val = snap[k]
                    if isinstance(val, (int, float)) and not isinstance(val, bool) and not isinstance(cur, bool):
                        setattr(vp, attr, float(val))
                        activated = True
                except Exception:
                    pass

        if callable(getattr(vp, "notify_scene_changed", None)):
            try:
                vp.notify_scene_changed()
            except Exception:
                pass

        for method_name in ("update", "repaint", "request_redraw", "refresh"):
            fn = getattr(vp, method_name, None)
            if callable(fn):
                try:
                    fn()
                    break
                except Exception:
                    pass

    _sanitize_native_views_container(scene)
    return activated


def _make_unique_scene_name(base_name: str, taken_names: set[str]) -> str:
    """Return base_name if unused, else base_name_1, base_name_2, etc."""
    clean_base = (base_name or "Scene").strip() or "Scene"
    if clean_base.lower() not in taken_names:
        return clean_base
    idx = 1
    while f"{clean_base}_{idx}".lower() in taken_names:
        idx += 1
    return f"{clean_base}_{idx}"


def _next_scene_number(all_names: Iterable[str]) -> int:
    """Find the next available integer for 'Scene <N>' based on existing names."""
    max_num = 0
    for name in all_names:
        if not name:
            continue
        m = re.match(r"^\s*scene\s+(\d+)\s*$", name.strip(), flags=re.IGNORECASE)
        if m:
            try:
                num = int(m.group(1))
                if num > max_num:
                    max_num = num
            except ValueError:
                pass
    return max_num + 1


class ScenesStore:
    """Stores SavedSceneFrame entries strictly per active model/document."""

    def __init__(self, app, settings: Optional[QSettings] = None):
        self._app = app
        self._settings = settings or QSettings()
        self._scenes: List[SavedSceneFrame] = []
        self.load()

    def _model_key(self) -> Optional[str]:
        """Return a unique key for the currently open model/document if available."""
        _, scene = _resolve_vp_and_scene(self._app)
        for obj in (
            getattr(self._app, "document", None),
            scene,
            getattr(self._app, "viewport", None),
        ):
            if obj is None:
                continue
            for attr in ("file_path", "filepath", "path", "document_path", "uuid", "id"):
                val = getattr(obj, attr, None)
                if isinstance(val, str) and val.strip():
                    return re.sub(r"[^A-Za-z0-9_.-]+", "_", val.strip())
        return None

    def _settings_key_for_model(self) -> Optional[str]:
        mk = self._model_key()
        if not mk:
            return None
        return f"{_SCENES_SETTINGS_PREFIX}/{mk}"

    def next_default_name(self) -> str:
        """Suggest 'Scene <next_num>' avoiding names already in plugin or native scenes."""
        names = [s.name for s in self._scenes] + discover_native_scene_names(self._app)
        taken = {n.strip().lower() for n in names if n and n.strip()}
        num = _next_scene_number(names)
        candidate = f"Scene {num}"
        while candidate.lower() in taken:
            num += 1
            candidate = f"Scene {num}"
        return candidate

    def find_index_by_name(self, name: str) -> Optional[int]:
        """Return existing scene index in plugin store for case-insensitive match, or None."""
        wanted = (name or "").strip().lower()
        if not wanted:
            return None
        for idx, s in enumerate(self._scenes):
            if s.name.strip().lower() == wanted:
                return idx
        return None

    def _supports_doc_data(self) -> bool:
        return callable(getattr(self._app, "document_data", None)) and callable(
            getattr(self._app, "set_document_data", None)
        )

    def load(self) -> List[SavedSceneFrame]:
        _, scene = _resolve_vp_and_scene(self._app)
        _sanitize_native_views_container(scene)

        if self._supports_doc_data():
            try:
                doc_payload = self._app.document_data(default=None)
                if isinstance(doc_payload, dict) and "scenes" in doc_payload:
                    self._scenes = _parse_scenes_list(doc_payload.get("scenes"))
                    return list(self._scenes)
            except Exception:
                pass

        model_key = self._settings_key_for_model()
        if model_key:
            raw = self._settings.value(model_key, "", type=str)
            if raw:
                try:
                    data = json.loads(raw)
                    self._scenes = _parse_scenes_list(data)
                    return list(self._scenes)
                except Exception:
                    pass

        self._scenes = []
        return list(self._scenes)

    def save(self):
        _, scene = _resolve_vp_and_scene(self._app)
        _sanitize_native_views_container(scene)
        raw_payload = [asdict(s) for s in self._scenes]
        payload = _extract_json_safe(raw_payload) or []

        model_key = self._settings_key_for_model()
        if model_key:
            self._settings.setValue(model_key, json.dumps(payload, ensure_ascii=False))

        if self._supports_doc_data():
            try:
                existing = self._app.document_data(default={})
                if not isinstance(existing, dict):
                    existing = {}
                updated = _extract_json_safe(dict(existing)) or {}
                updated["scenes"] = payload
                self._app.set_document_data(updated)
            except Exception:
                pass

    def all(self) -> List[SavedSceneFrame]:
        return list(self._scenes)

    def get(self, index: int) -> Optional[SavedSceneFrame]:
        if 0 <= index < len(self._scenes):
            return self._scenes[index]
        return None

    def upsert(self, scene: SavedSceneFrame, replace_index: Optional[int] = None) -> int:
        """Update existing scene when replace_index is given or name matches an existing scene."""
        if replace_index is not None and 0 <= replace_index < len(self._scenes):
            self._scenes[replace_index] = scene
            self.save()
            return replace_index

        existing_idx = self.find_index_by_name(scene.name)
        if existing_idx is not None:
            self._scenes[existing_idx] = scene
            self.save()
            return existing_idx

        self._scenes.append(scene)
        self.save()
        return len(self._scenes) - 1

    def remove(self, index: int) -> bool:
        if 0 <= index < len(self._scenes):
            self._scenes.pop(index)
            self.save()
            return True
        return False

    def remove_indices(self, indices: Iterable[int]) -> int:
        """Remove multiple scene indices safely in descending order."""
        valid = sorted({i for i in indices if isinstance(i, int) and 0 <= i < len(self._scenes)}, reverse=True)
        if not valid:
            return 0
        for idx in valid:
            self._scenes.pop(idx)
        self.save()
        return len(valid)


def _parse_scenes_list(raw_list) -> List[SavedSceneFrame]:
    parsed: List[SavedSceneFrame] = []
    if not isinstance(raw_list, list):
        return parsed
    for item in raw_list:
        if isinstance(item, dict) and item.get("name"):
            snap = item.get("scene_snapshot")
            safe_snap = _extract_json_safe(snap) if isinstance(snap, dict) else None
            parsed.append(
                SavedSceneFrame(
                    name=str(item["name"]),
                    width=int(item.get("width", 1920)),
                    height=int(item.get("height", 1080)),
                    fit_mode=str(item.get("fit_mode", "fit")),
                    scale_pct=int(item.get("scale_pct", 85)),
                    mask_opacity=int(item.get("mask_opacity", 140)),
                    show_thirds=bool(item.get("show_thirds", True)),
                    border_hex=str(item.get("border_hex", "#00d4ff")),
                    native_ref_name=str(item.get("native_ref_name", item["name"])),
                    scene_snapshot=safe_snap if isinstance(safe_snap, dict) else None,
                )
            )
    return parsed


def discover_native_scene_names(app) -> List[str]:
    """Read saved scene/view names from the active document scene."""
    names: List[str] = []
    _, scene = _resolve_vp_and_scene(app)
    views = _get_saved_views_container(scene)
    if views:
        for v in views:
            if _is_valid_native_view_obj(v):
                n = _view_name(v)
                if n:
                    names.append(n)

    if scene is not None:
        for attr in ("camera_scenes", "pages"):
            container = getattr(scene, attr, None)
            if isinstance(container, (list, tuple)):
                for item in container:
                    n = _view_name(item)
                    if n:
                        names.append(n)

    seen = set()
    unique: List[str] = []
    for n in names:
        key = n.lower()
        if key not in seen:
            seen.add(key)
            unique.append(n)
    return unique


def sync_from_native_scenes(store: ScenesStore, app) -> int:
    """Import native SavedView entries with full snapshot; rename collisions as <Name>_1."""
    _, scene = _resolve_vp_and_scene(app)
    _sanitize_native_views_container(scene)
    views = _get_saved_views_container(scene) or []

    existing_by_ref = {
        (s.native_ref_name or s.name).strip().lower(): s
        for s in store.all()
        if (s.native_ref_name or s.name).strip()
    }
    taken_names = {s.name.strip().lower() for s in store.all()}
    added = 0

    for v in views:
        if not _is_valid_native_view_obj(v):
            continue
        native_name = _view_name(v)
        if not native_name:
            continue

        snap = _saved_view_to_snapshot(v)
        ref_key = native_name.lower()

        if ref_key in existing_by_ref:
            target_scene = existing_by_ref[ref_key]
            target_scene.scene_snapshot = snap or target_scene.scene_snapshot
            continue

        unique_name = _make_unique_scene_name(native_name, taken_names)
        taken_names.add(unique_name.lower())
        new_frame = SavedSceneFrame(
            name=unique_name,
            native_ref_name=native_name,
            scene_snapshot=snap or None,
        )
        store.upsert(new_frame, replace_index=None)
        existing_by_ref[ref_key] = new_frame
        added += 1

    if added > 0:
        store.save()
    return added