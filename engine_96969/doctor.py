# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Check a machine for everything the 96969 engine needs. Changes nothing.

Run from the package folder:  python3 doctor.py
"""
import importlib.util
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGES = {"numpy": "numpy", "PIL": "Pillow"}
FILES = ["glyph.py", "run96969.py", "wave_engine/pen.py", "configs/wave_default.json", "tests/test_engine.py"]

print("python", sys.version.split()[0])
missing_pkg = [pip for mod, pip in PACKAGES.items() if importlib.util.find_spec(mod) is None]
for mod, pip in PACKAGES.items():
    print(f"package {pip:12s} {'MISSING' if pip in missing_pkg else 'ok'}")
ff = shutil.which("ffmpeg") is not None
print(f"ffmpeg          {'found' if ff else 'MISSING (needed only for the video file)'}")
missing_files = [f for f in FILES if not os.path.exists(os.path.join(HERE, f))]
for f in missing_files:
    print("missing file:", f)
ready = not missing_pkg and not missing_files
print("\nREADY" if ready else "\nBLOCKED: install the missing packages or restore the missing files.")
sys.exit(0 if ready else 1)
