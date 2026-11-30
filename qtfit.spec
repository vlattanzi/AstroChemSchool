# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for QtFit. Put this file in the ROOT of the repo
# (next to the "pyLabSpec-git" folder) and run:
#
#     pyinstaller qtfit.spec --noconfirm
#
# Optional: set QTFIT_BIN_DIR to a folder containing the spfit/spcat binaries
# for the current OS; they get bundled into <app>/bin and added to PATH at
# startup by packaging/rthook_path.py.

import os
import sys

ROOT = os.path.abspath(SPECPATH)
import glob
SRC = os.path.join(ROOT, "pyLabSpec-git")
_hits = glob.glob(os.path.join(SRC, "**", "GUIs", "qtfit.py"), recursive=True)
if not _hits:
    raise SystemExit("qtfit.py not found under %s" % SRC)
GUI = os.path.dirname(_hits[0])      # .../GUIs
PKG = os.path.dirname(GUI)           # .../pyLabSpec (parent of GUIs)
BIN = os.environ.get("QTFIT_BIN_DIR", "")

# ---------------------------------------------------------------------------
# data files: everything that is not Python code (*.ui, icons, resources, ...)
# Files inside GUIs/ are placed at the bundle root (qtfit.py looks for
# QtFitMainWindow.ui next to itself or in ./resources); other packages keep
# their relative path.
# ---------------------------------------------------------------------------
SKIP_DIRS = {"__pycache__", ".git", "docs", "tests", "test"}
SKIP_EXT = {".py", ".pyc", ".pyo"}

datas = []
for dirpath, dirnames, filenames in os.walk(PKG):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    base = GUI if dirpath.startswith(GUI) else PKG
    rel = os.path.relpath(dirpath, base)
    for f in filenames:
        if os.path.splitext(f)[1].lower() in SKIP_EXT:
            continue
        datas.append((os.path.join(dirpath, f), rel))

# spfit / spcat binaries (shipped as data so PyInstaller leaves them untouched)
if BIN and os.path.isdir(BIN):
    for f in sorted(os.listdir(BIN)):
        datas.append((os.path.join(BIN, f), "bin"))
else:
    print("WARNING: QTFIT_BIN_DIR not set or not found -> spfit/spcat NOT bundled")

hiddenimports = [
    "PyQt5.QtWebEngineWidgets",
    "PyQt5.QtWebEngineCore",
    "PyQt5.uic",
    "scipy.odr",
    "yaml",
    "requests",
    "packaging",
]

icon = os.path.join(GUI, "resources", "linespec.ico")
icon = icon if (sys.platform == "win32" and os.path.exists(icon)) else None

a = Analysis(
    [os.path.join(GUI, "qtfit.py")],
    pathex=[GUI, PKG],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[os.path.join(ROOT, "packaging", "rthook_path.py")],
    excludes=["tkinter", "PyQt4", "PySide2", "PySide6", "PyQt6", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,      # "onedir": faster start, fewer antivirus false positives than onefile
    name="QtFit",
    console=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="QtFit",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="QtFit.app",
        icon=None,
        bundle_identifier="org.pylabspec.qtfit",
        info_plist={"NSHighResolutionCapable": True},
    )
