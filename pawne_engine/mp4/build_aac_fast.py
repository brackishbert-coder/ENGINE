# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Build the C scale factor path of the AAC encoder.

    python3 -m pawne_engine.mp4.build_aac_fast

The engine runs without it: aac_encoder.shape_channel uses it when it is there and its own numpy when it
is not, and the two give the same answer (see tests/test_aac_fast.py).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "aac_fast.c"
LIBRARY = HERE / "libpawne_aac.so"


def compile_library(cc="gcc"):
    argv = [cc, "-O3", "-shared", "-fPIC", "-Wall", "-Wextra", "-std=c99", "-o", str(LIBRARY), str(SOURCE)]
    return subprocess.run(argv, capture_output=True, text=True), argv


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default="gcc")
    a = ap.parse_args(argv)
    done, cmd = compile_library(a.cc)
    if done.stdout.strip():
        print(done.stdout.strip())
    if done.stderr.strip():
        print(done.stderr.strip(), file=sys.stderr)
    if done.returncode:
        print("the compiler failed (%s). The engine still runs: the numpy path is used instead."
              % " ".join(cmd), file=sys.stderr)
        return 1
    print("built", LIBRARY)
    return 0


if __name__ == "__main__":
    sys.exit(main())
