# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""python -m pawne_engine.ingest --audio song.mp3 --structure a.md --art p.png --seed 7 --output film.mp4"""
import argparse
import sys

from .inputs import InputError, Request
from .produce import produce, report_json


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pawne_engine.ingest", description="Make a film from audio, diagram files and pictures.")
    ap.add_argument("--audio", help="one MP3 or WAV")
    ap.add_argument("--structure", nargs="*", default=[], help="Markdown, text or JSON diagram files")
    ap.add_argument("--art", nargs="*", default=[], help="BMP, JPEG or PNG pictures")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--output", required=True)
    ap.add_argument("--credit", action="append", default=[], help="a line for the end card; repeat for more")
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--toolkit", default="doodle", help="built-in name, trusted .py file to execute, or trusted Python module")
    ap.add_argument("--report", help="write the plan and findings here as JSON")
    a = ap.parse_args(argv)
    req = Request(output=a.output, audio=a.audio, structures=tuple(a.structure), art=tuple(a.art), seed=a.seed,
                  credits=tuple(a.credit), fps=a.fps, width=a.width, height=a.height, toolkit=a.toolkit)
    try:
        rep = produce(req)
    except (InputError, ValueError) as exc:
        print(f"Could not make the film: {exc}", file=sys.stderr)
        return 2
    if a.report:
        with open(a.report, "w", encoding="ascii") as f:
            f.write(report_json(rep))
    print(f"wrote {rep['output']}: {rep['duration_s']} s, {rep['arrows']} arrows, {rep['chapters']} sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
