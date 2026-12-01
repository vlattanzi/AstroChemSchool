# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for LLWP (Luis' Loomis-Wood Program), built from the
# official PyPI package ("pip install llwp"). Put this file in the ROOT of the
# repo and run:   pyinstaller llwp.spec --noconfirm
#
# LLWP uses PyQt6 while QtFit uses PyQt5, so it must be built in its OWN
# Python environment (see .github/workflows/build-llwp.yml).
#
# The program is started through its "llwp" console-script entry point, so we
# do not need to know the internal module layout: the spec looks up which
# packages the llwp distribution ships and bundles all of them.

import os
import sys
from importlib.metadata import distribution
from PyInstaller.utils.hooks import collect_submodules, collect_data_files, copy_metadata

ROOT = os.path.abspath(SPECPATH)

ENTRY_CODE = '''import sys
from importlib.metadata import entry_points

def _find(name):
    for ep in entry_points(group="console_scripts"):
        if ep.name == name:
            return ep
    raise SystemExit("entry point %r not found" % name)

if __name__ == "__main__":
    sys.exit(_find("llwp").load()())
'''
HOOK_DIR = os.path.join(ROOT, "build_hooks_llwp")
os.makedirs(HOOK_DIR, exist_ok=True)
ENTRY = os.path.join(HOOK_DIR, "llwp_entry.py")
with open(ENTRY, "w") as fh:
    fh.write(ENTRY_CODE)

# which top-level packages/modules does the llwp distribution contain?
tops = set()
for f in (distribution("llwp").files or []):
    p = f.parts
    if p[0].startswith("..") or p[0].endswith((".dist-info", ".egg-info")):
        continue
    if f.suffix == ".py":
        tops.add(p[0] if len(p) > 1 else f.stem)
print("LLWP top-level packages found:", sorted(tops))

datas = copy_metadata("llwp")            # needed so the entry point can be found at runtime
hiddenimports = ["pyckett", "wrapt", "pandas", "scipy", "matplotlib"]
for t in sorted(tops):
    hiddenimports += collect_submodules(t)
    datas += collect_data_files(t)

a = Analysis(
    [ENTRY],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    runtime_hooks=[os.path.join(ROOT, "rthook_llwp_geometry.py")],
    excludes=["PyQt5", "PySide2", "PySide6", "tkinter", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LLWP",
    console=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="LLWP")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="LLWP.app",
        icon=None,
        bundle_identifier="org.astrochemschool.llwp",
        info_plist={"NSHighResolutionCapable": True},
    )
