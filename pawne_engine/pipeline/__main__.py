# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import argparse, json
from .story_film import make_story_film

ap = argparse.ArgumentParser(prog="pawne_engine.pipeline")
ap.add_argument("song", nargs="?", help="a recording (mp3, wav). Leave it out and the engine composes a song from the pages"); ap.add_argument("--structures", nargs="*", default=[]); ap.add_argument("--themes", nargs="*", default=[])
ap.add_argument("--cast"); ap.add_argument("--mode", choices=["whole", "remix", "both"], default="whole"); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--seconds", type=float); ap.add_argument("--fps", type=int, default=12); ap.add_argument("--credits", nargs="*", default=[])
ap.add_argument("--world", type=int, choices=[2, 3, 4, 5], help="add a scene where a Life world of this many dimensions really runs"); ap.add_argument("--style"); ap.add_argument("--intensity", type=float, default=0.5); ap.add_argument("--workers", type=int, default=0); ap.add_argument("--out", default="film.mp4"); ap.add_argument("--script")
ap.add_argument("--reader", default="doodle", help="which reader turns pictures into structures"); ap.add_argument("--annotate", nargs="*", default=[], help="annotators run after the reader, in order"); ap.add_argument("--plugin", nargs="*", default=[], help="trusted Python files to execute; plugins have the same permissions as the engine"); ap.add_argument("--list-modules", action="store_true")
ap.add_argument("--show-story", action="store_true", help="also show the places and captions of the story that moves the art (off by default: the art is the picture)"); ap.add_argument("--motion", choices=["cutouts", "math", "moves"], default="cutouts", help="cutouts: characters read from the art, turned through four dimensions by the structure pages (default); math: Life drawn on the art's strokes; moves: the art moved by the cast"); ap.add_argument("--outline", action="store_true", help="draw the characters from the picture's own outlines instead of shapes drawn from their measurements"); ap.add_argument("--no-scaffold", action="store_true", help="leave out the world the characters live in (the sheets, the ribbons, the rings)"); ap.add_argument("--show-links", action="store_true", help="draw the links the structure pages add between characters (off by default)"); ap.add_argument("--no-art", action="store_true", help="draw the story itself instead of the art (the older look)")
a = ap.parse_args()
from ..modules import load_plugin, names, KINDS
[load_plugin(p) for p in a.plugin]
if a.list_modules:
    [print(f'{k:10s}', ', '.join(names(k))) for k in KINDS]; raise SystemExit
r = make_story_film(a.song or None, a.out, a.structures, a.themes, a.cast, a.mode, a.seed, a.seconds, a.fps, style=a.style, intensity=a.intensity, world=a.world, reader=a.reader, annotators=a.annotate, credits=a.credits, workers=a.workers, art=not a.no_art, show_story=a.show_story, motion=a.motion, show_links=a.show_links, interpret=not a.outline, scaffold=not a.no_scaffold)
print(r["output"], r["seconds"], "s", r["scenes"], "scenes", r["source"])
if a.script:
    json.dump(r["script"], open(a.script, "w"), indent=1)
