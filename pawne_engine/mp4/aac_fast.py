# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The C scale factor path, loaded if it has been built.

Build it with `python3 -m pawne_engine.mp4.build_aac_fast`. `PAWNE_AAC=python` forces the engine's own
numpy path even when the library is there, which is how the two are compared.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path

import numpy as np

LIBRARY = Path(__file__).resolve().parent / "libpawne_aac.so"
_lib = None
_tried = False


def library():
    global _lib, _tried
    if _tried:
        return _lib
    _tried = True
    if os.environ.get("PAWNE_AAC", "").lower() == "python" or not LIBRARY.is_file():
        return None
    try:
        lib = ctypes.CDLL(str(LIBRARY))
    except OSError:
        return None
    lib.sf_path.restype = ctypes.c_int
    lib.sf_path.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_double),
                            ctypes.c_int, ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_double),
                            ctypes.POINTER(ctypes.c_int32)]
    _lib = lib
    return _lib


def available():
    return library() is not None


def sf_path(cost, deltas, pens):
    """cost: (bands, candidates) float64. deltas: the steps, sorted. pens: each step's price.
    -> the chosen candidate index for each band."""
    lib = library()
    if lib is None:
        return None
    cost = np.ascontiguousarray(cost, np.float64)
    deltas = np.ascontiguousarray(deltas, np.int32)
    pens = np.ascontiguousarray(pens, np.float64)
    nbands, ncands = cost.shape
    path = np.zeros(nbands, np.int32)
    rc = lib.sf_path(nbands, ncands,
                     cost.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
                     len(deltas),
                     deltas.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                     pens.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
                     path.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)))
    if rc != 0:
        raise RuntimeError("the C scale factor path refused these arguments (%d)" % rc)
    return path.tolist()
