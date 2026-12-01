from pathlib import Path

geometry_file = Path.home() / ".llwp" / ".geometry"

try:
    if geometry_file.is_file() and geometry_file.stat().st_size == 0:
        geometry_file.unlink()
        print("LLWP: removed empty geometry file")
except OSError as exc:
    print(f"LLWP: could not clean geometry file: {exc}")
