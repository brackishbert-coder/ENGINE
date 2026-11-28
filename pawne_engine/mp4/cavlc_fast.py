# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The C P-slice writer, loaded if it has been built.

Build it with `python3 -m pawne_engine.mp4.build_cavlc_fast`. Without it the engine uses its own Python,
which writes the same bits; `PAWNE_CAVLC=python` forces that path even when the library is there, which is
how the two are compared (see tests/test_cavlc_fast.py).
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path

import numpy as np

LIBRARY = Path(__file__).resolve().parent / "libpawne_cavlc.so"
_lib = None
_tried = False

REASONS = {-1: "a coefficient too large for Baseline CAVLC",
           -2: "the output buffer was too small",
           -3: "bad arguments"}


class CavlcError(RuntimeError):
    pass


def library():
    """The loaded library, or None. Loading is tried once."""
    global _lib, _tried
    if _tried:
        return _lib
    _tried = True
    if os.environ.get("PAWNE_CAVLC", "").lower() == "python" or not LIBRARY.is_file():
        return None
    try:
        lib = ctypes.CDLL(str(LIBRARY))
    except OSError:
        return None
    lib.encode_p_slice.restype = ctypes.c_int
    lib.encode_p_slice.argtypes = [
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,                    # mbh, mbw, qp, since_idr
        *([ctypes.POINTER(ctypes.c_int32)] * 7),                                   # zl, zc0, zc1, dc0, dc1, cbp, mv
        ctypes.c_int, ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_int64), ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_uint8), ctypes.c_long,
    ]
    _lib = lib
    return _lib


def available():
    return library() is not None


def _p32(a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))


def encode_p_slice(mbh, mbw, qp, since_idr, zl, zc0, zc1, dc0, dc1, cbp, mv, regions):
    """-> (rbsp bytes, bits spent in each region, coded macroblocks, skipped macroblocks)

    Every array must be C-contiguous int32: zl (mbh*4, mbw*4, 16) in scan order, zc0/zc1
    (mbh*2, mbw*2, 16) in scan order, dc0/dc1 (mbh, mbw, 4), cbp (mbh, mbw), mv (mbh, mbw, 2).
    """
    lib = library()
    if lib is None:
        raise CavlcError("the C writer is not built; run python3 -m pawne_engine.mp4.build_cavlc_fast")
    x0 = np.ascontiguousarray([r[0] for r in regions], np.int32)
    x1 = np.ascontiguousarray([r[1] for r in regions], np.int32)
    region_bits = np.zeros(len(regions), np.int64)
    counts = np.zeros(2, np.int32)
    # the worst case is every macroblock sent whole; a generous buffer, grown once if it is ever short
    cap = 4096 + mbh * mbw * 1024
    for _ in range(4):
        out = np.zeros(cap, np.uint8)
        region_bits[:] = 0
        n = lib.encode_p_slice(
            mbh, mbw, qp, since_idr,
            _p32(zl), _p32(zc0), _p32(zc1), _p32(dc0), _p32(dc1), _p32(cbp), _p32(mv),
            len(regions), _p32(x0), _p32(x1),
            region_bits.ctypes.data_as(ctypes.POINTER(ctypes.c_int64)),
            counts.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), cap)
        if n == -2:
            cap *= 4
            continue
        if n < 0:
            raise CavlcError("the C writer refused this picture: %s" % REASONS.get(n, "error %d" % n))
        return out[:n].tobytes(), region_bits.tolist(), int(counts[0]), int(counts[1])
    raise CavlcError("the C writer kept running out of room, which should not happen")
