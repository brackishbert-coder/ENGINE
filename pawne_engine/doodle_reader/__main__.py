# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.doodle_reader PICTURE --out page.json [--overlay overlay.png] [--title TEXT] [--max-nodes N]"""
import argparse, json
from . import read_doodle, interpret_to_structure
from .reader import overlay

ap = argparse.ArgumentParser(description="Read a drawing as places, links and writing.")
ap.add_argument("picture")
ap.add_argument("--out", required=True)
ap.add_argument("--overlay")
ap.add_argument("--title", default="A drawing")
ap.add_argument("--max-nodes", type=int, default=18)
ap.add_argument("--gap", type=int, default=3)
a = ap.parse_args()
res = read_doodle(a.picture, max_nodes=a.max_nodes, gap=a.gap)
st = interpret_to_structure(res, a.title)
json.dump(st, open(a.out, "w"), indent=1)
if a.overlay:
    overlay(res, st, a.overlay)
print(json.dumps(st["readouts"]))
