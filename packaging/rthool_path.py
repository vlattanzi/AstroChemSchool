# PyInstaller runtime hook: make the bundled spfit/spcat executables findable.
# qtfit.py calls them by bare name via subprocess (e.g. ["spcat", basename]).
import os
import sys

_base = getattr(sys, "_MEIPASS", None)
if _base:
    _bin = os.path.join(_base, "bin")
    if os.path.isdir(_bin):
        os.environ["PATH"] = _bin + os.pathsep + os.environ.get("PATH", "")
