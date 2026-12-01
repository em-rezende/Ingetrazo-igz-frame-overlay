"""Build the distributable ZIP for the igz_frame_overlay IngeTrazo extension.

The community catalog expects a ZIP holding ONE folder with an ``__init__.py``
inside (the package IngeTrazo imports), so the archive is written as
``igz_frame_overlay/<files>`` straight from the source tree — no staging copy,
no caches, no development files.

    python build_zip.py

Prints the archive path, its file count and the SHA-256 to paste into the
catalog entry (``catalog/igz_frame_overlay.toml``).

The archive is reproducible: members are sorted and stored with a fixed
timestamp, so rebuilding the same sources yields the same file and the same
SHA-256. The root ``LICENSE`` ships inside the package as
``igz_frame_overlay/LICENSE`` — the source tree itself is left untouched.
"""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "igz_frame_overlay"
DIST = ROOT / "dist"
SKIP_DIRS = {"__pycache__"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
#: Fixed timestamp, so the archive does not change when files are touched.
STAMP = (1980, 1, 1, 0, 0, 0)


def version():
    """The version declared in the entry point (``VERSION = "1.0.0"``)."""
    text = (PACKAGE / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("igz_frame_overlay/__init__.py has no VERSION line")
    return match.group(1)


def members():
    """``(path, archive name)`` of everything that ships, in stable order."""
    for path in sorted(PACKAGE.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix in SKIP_SUFFIXES or SKIP_DIRS & set(path.parts):
            continue
        yield path, path.relative_to(ROOT).as_posix()


def write_member(archive, name, data):
    info = zipfile.ZipInfo(name, date_time=STAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    entry = PACKAGE / "__init__.py"
    if not entry.is_file():
        raise SystemExit(f"missing entry point: {entry}")
    licence = ROOT / "LICENSE"
    if not licence.is_file():
        raise SystemExit(f"missing {licence}")
    DIST.mkdir(exist_ok=True)
    target = DIST / f"igz_frame_overlay-v{version()}.zip"
    files = list(members())
    with zipfile.ZipFile(target, "w") as archive:
        for path, name in files:
            write_member(archive, name, path.read_bytes())
        write_member(archive, f"{PACKAGE.name}/LICENSE", licence.read_bytes())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"{target}  ({target.stat().st_size} bytes, {len(files) + 1} files)")
    print(f"sha256 = {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
