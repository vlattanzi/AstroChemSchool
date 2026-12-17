# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for QtFit. Put this file in the ROOT of the repo
# (next to the "pyLabSpec-git" folder) and run:
#
#     pyinstaller qtfit.spec --noconfirm
#
# Optional: set QTFIT_BIN_DIR to a folder containing the spfit/spcat binaries
# for the current OS; they get bundled into <app>/bin and added to PATH at
# startup by a runtime hook that this spec writes itself.

from PyInstaller.utils.hooks import collect_delvewheel_libs_directory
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
    "pyfftw",
    "bruker_opus_filereader",
    "scipy.odr",
    "yaml",
    "requests",
    "packaging",
]

if sys.platform == "win32":
    hiddenimports += [
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineCore",
        "PySide6.QtUiTools",
    ]
else:
    hiddenimports += [
        "PyQt5.QtWebEngineWidgets",
        "PyQt5.QtWebEngineCore",
        "PyQt5.uic",
        "PyQt5.sip",
    ]



icon = os.path.join(GUI, "resources", "linespec.ico")
icon = icon if (sys.platform == "win32" and os.path.exists(icon)) else None

# runtime hook: add the bundled spfit/spcat folder to PATH. Written here at
# build time so no separate file has to exist in the repo.
HOOK_CODE = """import os, sys
_base = getattr(sys, "_MEIPASS", None)
if _base:
    _bin = os.path.join(_base, "bin")
    if os.path.isdir(_bin):
        os.environ["PATH"] = _bin + os.pathsep + os.environ.get("PATH", "")
"""
_hook_dir = os.path.join(ROOT, "build_hooks")
os.makedirs(_hook_dir, exist_ok=True)
RTHOOK = os.path.join(_hook_dir, "rthook_path.py")
with open(RTHOOK, "w") as _fh:
    _fh.write(HOOK_CODE)

# Some modules import siblings by bare name (e.g. "import bruker_opus_filereader"
# inside Spectrum/), so every subfolder of pyLabSpec must be on the search path.
SEARCH = [GUI, PKG] + [
    os.path.join(PKG, d) for d in sorted(os.listdir(PKG))
    if os.path.isdir(os.path.join(PKG, d)) and d not in SKIP_DIRS and not d.startswith(".")
    and os.path.join(PKG, d) != GUI
]

# vamdclib (VAMDC catalog browser) loads parts of itself dynamically
try:
    from PyInstaller.utils.hooks import collect_submodules, collect_data_files
    hiddenimports += collect_submodules("vamdclib")
    datas += collect_data_files("vamdclib")
except Exception as _e:
    print("WARNING: vamdclib not bundled:", _e)

# Explicitly collect SciPy DLL dependencies (Windows)
scipy_datas, scipy_binaries = collect_delvewheel_libs_directory("scipy")

datas += scipy_datas
binaries = scipy_binaries

a = Analysis(
    [os.path.join(GUI, "qtfit.py")],
    pathex=SEARCH,
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[RTHOOK],
    excludes=[
        "tkinter", "PyQt4", "PySide2", "PyQt6", "IPython", "pytest"
    ] + (["PyQt5"] if sys.platform == "win32" else ["PySide6"]),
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
