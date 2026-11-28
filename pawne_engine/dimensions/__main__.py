# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.dimensions --dims 3 --generations 24 --seed 1 --out world.wav
Runs Life in N dimensions under the exact lifted rule, prints the rule and the population, and writes the births as sound."""
import argparse
from . import score_from_run
from ..music import render, write_wav

ap = argparse.ArgumentParser(); ap.add_argument("--dims", type=int, default=3); ap.add_argument("--size", type=int)
ap.add_argument("--generations", type=int, default=24); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--out", default="world.wav")
a = ap.parse_args()
from ..pipeline.world_scene import make_world
w = make_world(a.dims, a.seed, a.generations)                       # a living flat world lifted by stacking, then run under the exact rule
write_wav(a.out, render(score_from_run(w["boards"])))
r = w["rule"]
print(f"{a.dims} dimensions, born {r['born'][0]} to {r['born'][1]}, stays {r['stays'][0]} to {r['stays'][1]}; population {w['pops'][0]} -> {w['pops'][-1]}; "
      f"layers agree with the flat world: {w['agrees']}; sound in {a.out}")
