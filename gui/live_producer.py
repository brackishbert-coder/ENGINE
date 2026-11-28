#!/usr/bin/env python3
# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Draw a record's panels and write the raw pictures out, frame by frame, for something else to show.

The film's panels are already streams: cutout_scene, film.street_frames, film.town_frames and
firstperson_scene each hand back one drawn frame at a time. stream_film pushes those into the engine's
H.264 encoder. This pushes them out as plain RGB instead, so a window can put them on screen as they are
drawn. Nothing is encoded, which is about two fifths of a frame's work saved.

    python3 gui/live_producer.py --record R --panel town --town DIR --main-street F --fps 12 > /dev/null

First a line of JSON on stdout saying the size and what is being drawn, then width*height*3 bytes a frame.
Progress and anything that goes wrong go to stderr. The town panel needs no art, so it starts at once;
the others read the art first, which takes about a minute at the record's own detail.

    --panel town     the town map, no art needed, the quickest to start
    --panel street   Main Street
    --panel art      the art world
    --panel first    what one worker sees (needs the art world drawn in step)
    --panel all      all four side by side, as the film has them
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # the folder that holds pawne_engine/

PANEL = (720, 480)
CACHE = Path(__file__).resolve().parent / "art_cache"

# one voice each, so you can tell who is speaking without reading the tag
VOICES = {"#io+": "tenor", "#io-": "alto", "#ONE": "child", "#ZRO": "bass", "#TRASH": "robot"}


class Speaker:
    """Says the walkers' lines aloud while the picture is drawn.

    The engine's own synthesiser runs about sixty times faster than speech, so a line is made the moment
    it is wanted. One line is said at a time and a line that has waited too long is dropped rather than
    queued up, because a live view that falls behind its own picture is worse than a line missed.
    """

    def __init__(self, stale=9.0, depth=5):
        # Both walkers at a meeting ask each other, so one meeting is four lines at the same instant and
        # they have to queue. The next meeting is usually ten seconds or more away, so a queue this deep
        # empties in time; anything still waiting after `stale` seconds is let go rather than said late.
        self.player = shutil.which("paplay") or shutil.which("aplay")
        self.q = queue.Queue(maxsize=depth)
        self.stale = stale
        self.said = 0
        self.dropped = 0
        self.current = None          # (worker, line) while it is being heard, with a short tail after
        self.tail = 0.4
        self.thread = None
        if self.player:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def saying(self):
        """[(worker, line)] for whatever is being heard right now, or []."""
        now = self.current
        return [now] if now else []

    def why_not(self):
        return None if self.player else "no paplay or aplay, so nothing can be heard"

    def offer(self, text, who):
        """Say this if there is room; if the queue is full the line is let go."""
        if not self.player or not text:
            return
        try:
            self.q.put_nowait((text, who, time.time()))
        except queue.Full:
            self.dropped += 1

    def _run(self):
        import numpy as np
        from pawne_engine.speech import say, voice
        while True:
            text, who, asked = self.q.get()
            if time.time() - asked > self.stale:
                self.dropped += 1
                continue
            try:
                samples, sr = say(text, voice(VOICES.get(who, "narrator")))
                path = Path(tempfile.gettempdir()) / ("pawne_live_%d.wav" % os.getpid())
                with wave.open(str(path), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
                    w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
                self.current = (who, text)
                subprocess.run([self.player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.said += 1
                if self.q.empty():                       # hold the last line a moment so it does not blink out
                    time.sleep(self.tail)
                self.current = None
            except Exception as exc:                       # a line that will not speak must not stop the picture
                self.current = None
                print("could not say a line: %s" % exc, file=sys.stderr, flush=True)


def read_art(paths, seed, side, use_cache=True):
    """The art as the engine reads it, kept on disk so switching panels does not read it again.

    Reading three photographs at 1200 px takes about three quarters of a minute and the answer is the
    same every time, so it is written to gui/art_cache/ under a name made from the files' own paths,
    sizes and times together with the seed and the detail. Nothing but this program writes there, and
    a cache that will not load is simply read again. -> (art, came from the cache)"""
    from pawne_engine.characters.extract import read_page
    from pawne_engine.queues.art_canvas import merge
    names = [f"art_{q + 1}" for q in range(len(paths))]
    try:
        stamp = [(str(Path(x).resolve()), Path(x).stat().st_size, int(Path(x).stat().st_mtime)) for x in paths]
        key = hashlib.sha256(repr((stamp, seed, side)).encode()).hexdigest()[:16]
        kept = CACHE / ("art_%s.pickle" % key)
    except OSError:
        kept = None
    if use_cache and kept is not None and kept.is_file():
        try:
            return pickle.loads(kept.read_bytes()), True
        except Exception as exc:                                    # a cache that cannot be read is no cache
            print("the kept art could not be read (%s); reading the pictures again" % exc, file=sys.stderr, flush=True)
    art = merge([read_page(x, seed, side=side, need=5) for x in paths], names)
    if use_cache and kept is not None:
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            kept.write_bytes(pickle.dumps(art, protocol=5))
        except OSError as exc:
            print("the art could not be kept for next time (%s)" % exc, file=sys.stderr, flush=True)
    return art, False
NEEDS_ART = {"street", "art", "first", "all"}
NEEDS_STRUCTURES = {"art", "first", "all"}


def find_creatures(record):
    """The episode's own walker drawings, if the project keeps them: government/.../film/ep2/sprites.py."""
    base = Path(record).resolve().parent
    for up in [base] + list(base.parents)[:3]:
        for hit in sorted(up.glob("government/**/film/ep2/sprites.py")):
            return str(hit)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--record", required=True)
    ap.add_argument("--panel", default="town", choices=["town", "street", "art", "first", "all"])
    ap.add_argument("--town", required=True, help="the folder holding town.py")
    ap.add_argument("--main-street", required=True)
    ap.add_argument("--art", nargs="*", default=[])
    ap.add_argument("--structures", nargs="*", default=[])
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--seed", type=int, default=88)
    ap.add_argument("--viewer", type=int, default=1)
    ap.add_argument("--start", type=float, default=0.0, help="seconds into the record to begin at")
    ap.add_argument("--seconds", type=float, default=None, help="how much to draw; the rest of the record by default")
    ap.add_argument("--no-pace", action="store_true", help="draw as fast as it can instead of at the record's own speed")
    ap.add_argument("--no-art-cache", action="store_true", help="read the art pictures again instead of using the kept copy")
    ap.add_argument("--rings", action="store_true", help="Main Street: plain rings, as before, instead of the drawn bodies")
    ap.add_argument("--quiet-street", action="store_true", help="Main Street: no spoken lines over the workers")
    ap.add_argument("--creatures", default=None,
                    help="a file that draws the walkers (the episode's own sprites.py); found beside the record by default")
    ap.add_argument("--no-creatures", action="store_true", help="use the engine's own drawn bodies instead")
    ap.add_argument("--no-speak", action="store_true", help="do not say the walkers' lines aloud")
    ap.add_argument("--no-seek", action="store_true",
                    help="start the art world fresh at the given moment instead of living it forward from nought "
                         "(quick, but it is then a new world wearing a late clock)")
    ap.add_argument("--earn", default="read+open",
                    help="what earns a worker an axis of the art space: read, open, axis, joined by +. "
                         "'none' lets it resolve every axis the world has, as before.")
    ap.add_argument("--dimensions", type=int, default=5,
                    help="how many axes the art world has; the first-person view shows a gauge for every one past "
                         "its two. The run's own town reached far more than five.")
    a = ap.parse_args()

    if a.panel in NEEDS_ART and len(a.art) < 1:
        sys.exit("the %s panel needs --art" % a.panel)
    if a.panel in NEEDS_STRUCTURES and len(a.structures) < 1:
        sys.exit("the %s panel needs --structures" % a.panel)

    os.environ["PAWNE_MAIN_STREET"] = str(Path(a.main_street).resolve())
    sys.path.insert(0, str(Path(a.town).resolve()))

    import numpy as np
    from PIL import Image
    from pawne_engine.director.toolkit import get_toolkit
    from pawne_engine.queues.film import QueueHook, street_frames, town_frames
    from pawne_engine.queues.script import WORKERS
    import town as T

    rec = json.loads(Path(a.record).read_text(encoding="utf-8"))
    pos = np.load(a.record + ".pos.npy")
    whole = float(rec["seconds"])
    start = max(0.0, min(a.start, whole))
    seconds = float(a.seconds) if a.seconds else (whole - start)
    fps = a.fps
    n = max(1, int(seconds * fps))

    wants = {"town": ["town"], "street": ["street"], "art": ["art"],
             "first": ["art", "first"], "all": ["street", "art", "first", "town"]}[a.panel]
    shown = ["street", "art", "first", "town"] if a.panel == "all" else [a.panel]
    width = PANEL[0] * (4 if a.panel == "all" else 1)
    header = {"width": width, "height": PANEL[1], "fps": fps, "frames": n, "panel": a.panel,
              "start": round(start, 3), "seconds": round(seconds, 3), "shown": shown,
              "supersample": int(os.environ.get("PAWNE_SUPERSAMPLE", "2")),
              "reads_art": a.panel in NEEDS_ART}
    out = sys.stdout.buffer
    out.write((json.dumps(header) + "\n").encode("utf-8"))
    out.flush()

    art = structures = None
    if a.panel in NEEDS_ART:
        side = int(rec.get("art_detail", 560))
        print("getting the art at %d px" % side, file=sys.stderr, flush=True)
        t0 = time.time()
        art, from_cache = read_art(a.art, a.seed, side, use_cache=not a.no_art_cache)
        print("art %s in %.1f s" % ("taken from the kept copy" if from_cache else "read from the pictures",
                                    time.time() - t0), file=sys.stderr, flush=True)
    if a.panel in NEEDS_STRUCTURES:
        from pawne_engine.pipeline.story_film import _structure
        structures = [_structure(p) for p in a.structures]

    # which worker is being watched can change while this runs: the window writes "viewer N" on stdin, and
    # nothing restarts. The art world does not depend on who is watching, so there is nothing to redo.
    watching = {"viewer": a.viewer}

    def listen():
        for line in iter(sys.stdin.readline, ""):
            parts = line.split()
            if len(parts) == 2 and parts[0] == "viewer" and parts[1].isdigit():
                v = int(parts[1])
                if 0 <= v < len(WORKERS) and v != watching["viewer"]:
                    watching["viewer"] = v
                    print("now watching %s" % WORKERS[v], file=sys.stderr, flush=True)

    threading.Thread(target=listen, daemon=True).start()

    tk = get_toolkit("doodle")
    hook = None
    streams = []
    if a.panel in NEEDS_STRUCTURES:
        from pawne_engine.pipeline.cutout_scene import cutout_frames
        seek = 0 if a.no_seek else int(round(start * fps))
        hook = QueueHook(rec, "+".join(f"art_{q + 1}" for q in range(len(a.art))),
                         0.0 if seek else start, start + seconds)
        hook.wants_vertices = True
        hook.machines_look = "art_readings" in rec
        hook.shape = "drawn"

    def art_stream():
        from pawne_engine.pipeline.cutout_scene import cutout_frames
        if seek:
            print("living the art world forward %d frames to reach %.1fs" % (seek, start), file=sys.stderr, flush=True)
        return cutout_frames(tk, {"beat": "party", "start": 0.0 if seek else start, "end": start + seconds},
                             art, structures, {}, fps, a.seed, max(2, a.dimensions), False, False, True, hook,
                             skip=seek)

    def first_stream(B):
        from pawne_engine.pipeline.firstperson_scene import first_person_frames

        def viewer_of(f):
            track = rec["art_track"][min(len(rec["art_track"]) - 1, int(start + f / fps))][watching["viewer"]]
            c = hook._char(track)
            return c if c is not None else 0

        earned_by = None
        if a.earn and a.earn.lower() != "none":
            from pawne_engine.queues.earned import earned, axes_at
            curve = earned(rec, tuple(a.earn.split("+")))
            print("each worker begins flat and earns its way up (%s): %s" % (a.earn,
                  ", ".join("%s %d" % (w, 2 + (curve.get(w, [(0, 0)])[-1][1] if curve.get(w) else 0)) for w in WORKERS)),
                  file=sys.stderr, flush=True)
            earned_by = lambda f: axes_at(curve.get(WORKERS[watching["viewer"]]) or [], start + f / fps)
        return first_person_frames(tk, art, hook.rec, hook.verts, viewer_of, "the worker being watched", a.seed, fps, n,
                                   resolved=earned_by)

    # the lines the walkers say, from the record's own exchanges, spoken as the picture reaches them
    speaker, talk, next_line = None, [], 0
    if "street" in wants and not a.quiet_street and not a.no_speak:
        from pawne_engine.queues.film import _said
        every = sorted((x for x in rec["events"] if x["event"] == "exchange"), key=lambda x: x["t"])
        talk = [e for e in every if start <= e["t"] < start + seconds]
        speaker = Speaker()
        if speaker.why_not():
            print("not speaking: %s" % speaker.why_not(), file=sys.stderr, flush=True)
            speaker = None
        else:
            print("%d lines to say, one voice each (%s)"
                  % (len(talk) * 2, ", ".join("%s %s" % (k, v) for k, v in VOICES.items())),
                  file=sys.stderr, flush=True)

    gens = {}
    if "street" in wants:
        crew = None if a.no_creatures else (a.creatures or find_creatures(a.record))
        if crew:
            print("the walkers are drawn by %s" % crew, file=sys.stderr, flush=True)
        gens["street"] = street_frames(tk, rec, pos, art, a.seed, start, start + seconds, fps, T,
                                       bodies=not a.rings, dialogue=not a.quiet_street, creatures=crew,
                                       viewer=lambda: watching["viewer"],
                                       band=(lambda _t: speaker.saying()) if speaker is not None else None)
    if "art" in wants:
        gens["art"] = art_stream()
    if "town" in wants:
        gens["town"] = town_frames(tk, rec, T, a.seed, start, start + seconds, fps)
    if "first" in wants:
        gens["first"] = first_stream(gens.get("art"))

    from pawne_engine.queues.stream_film import release
    t_start = time.time()
    try:
        for f in range(n):
            drawn = {}
            if "art" in gens:                       # the art world first: the first-person view reads what it fills in
                drawn["art"] = next(gens["art"])
            if "first" in gens:
                d = next(gens["first"])
                while d is None:
                    d = next(gens["first"])
                drawn["first"] = d
            for name in ("street", "town"):
                if name in gens:
                    drawn[name] = next(gens[name])
            if a.panel == "all":
                frame = Image.new("RGB", (width, PANEL[1]))
                for i, name in enumerate(shown):
                    dd = drawn[name]
                    frame.paste(dd.render(dd.specs[-1][0]).convert("RGB").resize(PANEL), (i * PANEL[0], 0))
                    release(dd)
            else:
                dd = drawn[a.panel]
                frame = dd.render(dd.specs[-1][0]).convert("RGB")
                if frame.size != PANEL:
                    frame = frame.resize(PANEL)
                release(dd)
                for name, g in drawn.items():       # panels drawn only to keep the chosen one fed
                    if name != a.panel:
                        release(g)
            if not a.no_pace:                   # the record's own clock: wait if the drawing has run ahead
                due = t_start + (f + 1) / fps
                behind = due - time.time()
                if behind > 0:
                    time.sleep(behind)
            out.write(frame.tobytes())
            out.flush()
            if speaker is not None:
                now = start + f / fps
                while next_line < len(talk) and talk[next_line]["t"] <= now:
                    e = talk[next_line]; next_line += 1
                    ask, offer = _said(rec, e, rec["items"])
                    speaker.offer(ask, e["asker"])
                    speaker.offer(offer, e["presenter"])
            if f and f % (fps * 5) == 0:
                spent = time.time() - t_start
                print("%d frames, %.1f a second" % (f, f / spent), file=sys.stderr, flush=True)
    except (BrokenPipeError, KeyboardInterrupt):
        pass
    finally:
        if speaker is not None and (speaker.said or speaker.dropped):
            print("said %d lines, let %d go" % (speaker.said, speaker.dropped), file=sys.stderr, flush=True)
        try:
            out.close()
        except BrokenPipeError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
