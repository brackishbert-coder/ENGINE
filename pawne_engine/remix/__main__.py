# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.remix SONG --mode whole|remix [--seed N] [--intensity 0..1] --out out.wav [--plan plan.json]"""
import argparse, json
from . import remix_file, list_styles

ap = argparse.ArgumentParser(prog="pawne_engine.remix")
ap.add_argument("song", nargs="?"); ap.add_argument("--style", help="electronic style laid over the remix"); ap.add_argument("--list-styles", action="store_true"); ap.add_argument("--plugin", nargs="*", default=[], help="trusted Python files to execute; plugins have the same permissions as the engine"); ap.add_argument("--mode", choices=["whole", "remix", "both"], default="whole")
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--intensity", type=float, default=0.5)
ap.add_argument("--out", default="remix.wav"); ap.add_argument("--plan")
a = ap.parse_args()
from ..modules import load_plugin
[load_plugin(p) for p in a.plugin]
if a.list_styles or not a.song:
    [print(f'{k:14s}{v}') for k, v in list_styles().items()]; raise SystemExit
an, plan, res = remix_file(a.song, a.out, a.mode, a.seed, a.intensity, a.style)
print(f"{a.out}  {res.shape[1]/48000:.1f} s  tempo {an['bpm']}  bars {an['readouts']['bars']}  sections {an['readouts']['sections']}  steps {len(plan)}")
if a.plan:
    json.dump({"analysis": {k: v for k, v in an.items() if k != "beats"}, "plan": plan}, open(a.plan, "w"), indent=1)
