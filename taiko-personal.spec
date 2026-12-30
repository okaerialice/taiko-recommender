# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the taiko-recommender Windows portable build.

Produces a single-file executable that embeds the static site and the
dataset, so a fresh machine can query osu!taiko without installing Python.

Build with:
    python -m pip install pyinstaller
    python build_portable.py

The resulting ``dist/taiko-personal.exe`` is self-contained: it serves the
personal analysis page at ``/`` and reads the public dataset from its own
bundle.  Optional user overrides (``config.json``, an external
``data/recommend.json``) are looked up next to the executable, so the bundle
itself never has to change.
"""

import os

# Paths are resolved relative to this spec file's directory.
ROOT = os.path.abspath(os.getcwd())

# Files that must travel inside the bundle: the pages, their assets and the
# dataset.  Kept in sync with serve.py's ALLOWED_STATIC allowlist.
STATIC_FILES = [
    "index.html",
    "personal.html",
    "personal-en.html",
    "styles.css",
    "app.js",
    "personal.js",
    "api-config.js",
    "data/recommend.json",
]

datas = [(path, os.path.dirname(path) or ".") for path in STATIC_FILES]

# personal_analysis.py is imported by serve.py at runtime; make sure the
# module is importable from the bundle.
hiddenimports = ["personal_analysis", "validate_dataset"]

a = Analysis(
    ["serve.py"],
    pathex=[ROOT, os.path.join(ROOT, "scripts")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="taiko-personal",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
