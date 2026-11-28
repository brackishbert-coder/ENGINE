# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.mapping MAP.json --out heard.wav [--seconds N]        a hand-written map (see mapping/build.py for the format)
python -m pawne_engine.mapping --structure page.json --out heard.wav            a doodle page turned into a map and walked
What comes out is what the walker hears: stereo sound, with the closest approach to each source printed."""
import argparse, json
from pathlib import Path
from . import hear
from .build import world_from_json, world_from_structure
from ..music import write_wav

ap = argparse.ArgumentParser(description="Walk a map and hear it.")
ap.add_argument("map", nargs="?"); ap.add_argument("--structure"); ap.add_argument("--out", default="heard.wav")
ap.add_argument("--seconds", type=float); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--speed", type=float)
a = ap.parse_args()
if bool(a.map) == bool(a.structure):
    ap.error("give either a map file or --structure")
secs = a.seconds or 30.0
if a.structure:
    w, route, speed, loop = world_from_structure(json.loads(Path(a.structure).read_text()), a.seed, secs)
else:
    w, route, speed, loop = world_from_json(json.loads(Path(a.map).read_text()), Path(a.map).resolve().parent, secs)
speed = a.speed or speed
path = w.route_of(route, speed, loop)
audio, readout = hear(w, path, seconds=secs)
write_wav(a.out, audio)
print(f"{a.out}  {audio.shape[1] / 48000:.1f} s  route of {len(route)} places; readout: {json.dumps(readout, default=lambda o: round(float(o), 3))}")
