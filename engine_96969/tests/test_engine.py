# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Tests for the 96969 engine. Run from the package folder:  python3 tests/test_engine.py

Each test prints PASS or FAIL with what it measured. The last line counts them.
"""
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from wave_engine import config, sim as S                       # noqa: E402
from wave_engine.render import run                             # noqa: E402
import glyph as G                                              # noqa: E402

results = []


def report(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


# ---- config -----------------------------------------------------------------
try:
    config.load(overrides={"dimz": 4}); report("unknown config key is refused", False)
except ValueError:
    report("unknown config key is refused", True)
try:
    config.load(overrides={"dims": 4}); report("lists must match dims", False)
except AssertionError:
    report("lists must match dims", True)

# ---- simulation -------------------------------------------------------------
cfg = config.load()
a, b = S.simulate(cfg), S.simulate(cfg)
report("same config, same run", S.fingerprint(a) == S.fingerprint(b), S.fingerprint(a)[:16])
report("releases land on bar lines",
       all(abs(d["t"] / cfg.bar - round(d["t"] / cfg.bar)) < 1e-6 for d in a["drops"]), f"{len(a['drops'])} releases")
report("each release is one beat after its gate opens",
       all(any(abs(g["end"] - d["t"]) < 1e-6 and abs(g["end"] - g["start"] - cfg.beat) < 1e-6 for g in a["gates"])
           for d in a["drops"]))
report("a release changes the view plane", all(d["plane_from"] != d["plane_to"] for d in a["drops"]))
P = a["ctrl"]["P"]; Q = a["ctrl"]["Q"]
ortho = max(np.abs((P * P).sum(1) - 1).max(), np.abs((Q * Q).sum(1) - 1).max(), np.abs((P * Q).sum(1)).max())
report("the view stays orthonormal", ortho < 1e-6, f"worst {ortho:.1e}")
report("two-tooth hits are the hard ones",
       all((s["teeth"] == 2) == (s["severity"] > cfg.two_teeth_severity) for s in a["strikes"]))
nc = S.simulate(config.load(overrides={"coupling": 0.0}))
report("coupling changes the run", S.fingerprint(nc) != S.fingerprint(a))
late = S.simulate(config.load(overrides={"two_teeth_severity": 1e9}))
report("no hard hits, never two teeth", all(s["teeth"] == 1 for s in late["strikes"]))

# ---- glyph rule: regression against the reference run -----------------------
# The 96969 piece (88 seconds, default config) must give 34 fits, 2 new engines and 15 gaps.
piece = config.load(overrides={"seconds": 88.0})
levels = G.raw_levels(S.simulate(piece), piece, piece.bar)
omega, ledger = G.run_glyph(levels)
counts = {k: sum(1 for e in ledger if e["kind"] == k) for k in ("fit", "new mark", "gap")}
report("reference counts: 34 fits, 2 new engines, 15 gaps", counts == {"fit": 34, "new mark": 2, "gap": 15}, str(counts))
report("new engines only where love is present",
       all(e["obs"][1] == 1 for e in ledger if e["kind"] == "new mark"))
report("gaps only where love is absent",
       all(e["obs"][1] == 0 for e in ledger if e["kind"] == "gap"))

# ---- a short full build, other dimension count ------------------------------
with tempfile.TemporaryDirectory() as tmp:
    c4 = config.load(overrides={"dims": 4, "modes": [1, 2, 3, 5], "freqs_hz": [0.5, 0.7, 1.0, 1.4],
                                "amps": [1, 0.8, 0.6, 0.5], "ratios": [1, 1.25, 1.5, 2],
                                "seconds": 12.0, "capacities": [3], "credits_ms": 1000, "intro_draw_frames": 6,
                                "out_dir": tmp, "basename": "t4", "make_mp4": False})
    with redirect_stdout(io.StringIO()):
        rep = run(c4, log=lambda *_: None)
    report("4-D build passes its own checks", all(rep["checks"].values()),
           ", ".join(k for k, v in rep["checks"].items() if not v) or f"{rep['counts']['releases']} releases")
    report("4-D build writes picture, sound, events and report",
           all(os.path.getsize(os.path.join(tmp, f)) > 0 for f in
               ("t4.gif", "t4.wav", "t4_events.json", "t4_report.json")))

print(f"\n{sum(results)} of {len(results)} pass")
sys.exit(0 if all(results) else 1)
