# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.music --seed 1 --bars 16 --out piece.wav\npython -m pawne_engine.music --structure page.json --seed 3 --out walk.wav     (music from a doodle structure)"""
import argparse
import json
from . import compose, compose_from_structure, render, write_wav, levels

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--bars", type=int, default=16)
ap.add_argument("--tempo", type=float, default=96.0)
ap.add_argument("--scale", default="minor")
ap.add_argument("--structure", help="a structure JSON, for example from the doodle interpreter")
ap.add_argument("--steps", type=int, default=64)
ap.add_argument("--out", default="piece.wav")
a = ap.parse_args()
score = compose_from_structure(json.load(open(a.structure)), a.seed, a.steps, scale=a.scale) if a.structure else compose(a.seed, a.bars, a.tempo, scale=a.scale)
pcm = render(score)
write_wav(a.out, pcm)
print(a.out, f"{pcm.shape[1] / 48000:.1f} s", levels(pcm))
