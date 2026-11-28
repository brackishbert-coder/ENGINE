# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The queue government film in one continuous pass, made only with the engine (owner D65).

One art world runs from the first second of the record to the last: every structure page read (D64), all the art on one canvas, each
piece drawn as the machines read it (D60-D62). The four panels are streams; each frame is drawn by the doodle director, written
straight into the engine's own MP4 writer (its own H.264 and AAC encoders and muxer) and let go, so nothing is held for the whole
film and nothing is cut or stitched. The sound is the song read by the engine's own reader, followed by remixes made by the engine's
remix engine, joined by the engine's own arranger, and encoded by the engine's own AAC encoder in the same file. No outside programs.

    python3 -m pawne_engine.queues.stream_film --record R --art A1 A2 A3 --structures S1 .. S6 --town DIR --main-street JSON \
        --song SONG.wav --remix techno:1 house:2 ambient:3 trance:4 --fps 10 --out FILM.mp4
"""
from __future__ import annotations
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
from PIL import Image

from ..director.toolkit import get_toolkit
from ..characters.extract import read_page
from ..pipeline.cutout_scene import cutout_frames
from ..pipeline.story_film import _structure
from ..pipeline.firstperson_scene import first_person_frames
from ..mp4.av_engine import AVSpec, encode_av
from .film import QueueHook, street_frames, town_frames
from .art_canvas import merge
from .script import WORKERS

PANEL = (720, 480)


def release(d):
    """a frame has been drawn and written: let the director forget it (the stream keeps nothing it no longer needs)"""
    d.specs.clear(); gone = set()
    for g, v in list(d.state["reveal"].items()):
        if v == 0:
            d.groups.pop(g, None); d.state["reveal"].pop(g, None); gone.add(g)
    if gone and hasattr(d, "order"):
        d.order[:] = [g for g in d.order if g not in gone]


def soundtrack(song_path, remixes, seconds, crossfade_ms=12.0):
    """the song, then each remix (style:seed) made from it, joined by the engine's arranger; exactly `seconds` long at 48 kHz.
    -> (2 x samples float32, [(name, start s, length s)])"""
    from ..readers.formats import read_audio
    from ..ingest.sync import to_48k
    from ..remix.analysis import analyse
    from ..remix.render import arrange as remix_arrange
    from ..music.slicer import arrange as join, RATE
    s, r = read_audio(song_path)
    pcm = to_48k(s, r); pcm = pcm.T if pcm.shape[0] != 2 else pcm
    pieces = [np.asarray(pcm, np.float32)]; names = ["song"]
    for spec in remixes:
        style, seed = (spec.split(":") + ["0"])[:2]
        res, _ = remix_arrange(pieces[0], analyse(pieces[0]), "remix", int(seed), 0.5, style)
        pieces.append(np.asarray(res, np.float32)); names.append(f"{style} remix (seed {seed})")
    need = int(round(seconds * RATE))
    order = list(range(len(pieces)))
    while sum(p.shape[1] for p in (pieces[i] for i in order)) < need:          # not long enough: the run of pieces goes round again
        order += list(range(len(pieces)))
    out = np.asarray(join(pieces, order, crossfade_ms=crossfade_ms), np.float32)
    out = out if out.shape[0] == 2 else out.T
    plan, t = [], 0.0
    for i in order:
        plan.append((names[i], round(t, 2), round(pieces[i].shape[1] / RATE, 2))); t += pieces[i].shape[1] / RATE
    return out[:, :need], [p for p in plan if p[1] < seconds]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--record", required=True); ap.add_argument("--art", nargs="+", required=True); ap.add_argument("--structures", nargs="+", required=True)
    ap.add_argument("--town", required=True); ap.add_argument("--main-street", required=True)
    ap.add_argument("--song", required=True, help="WAV or MP3 (what the engine reads)")
    ap.add_argument("--remix", nargs="*", default=[], help="style:seed for each remix after the song")
    ap.add_argument("--fps", type=int, default=10); ap.add_argument("--seed", type=int, default=88)
    ap.add_argument("--viewer", type=int, default=1, help="which worker the first-person panel follows (index into the workers)")
    ap.add_argument("--seconds", type=float, default=None, help="draw only this much from the start (a check); default the whole record")
    ap.add_argument("--qp", type=int, default=28, help="the engine's compressing encoder's quantizer (lower = finer, larger)")
    ap.add_argument("--keyframe-every", type=int, default=300, help="frames between keyframes")
    ap.add_argument("--target-mb", type=float, default=None, help="rate control: aim the picture at this many megabytes (the quantizer follows)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    os.environ["PAWNE_MAIN_STREET"] = str(Path(a.main_street).resolve()); sys.path.insert(0, str(Path(a.town).resolve()))
    import town as T
    rec = json.loads(Path(a.record).read_text(encoding="utf-8")); pos = np.load(a.record + ".pos.npy")
    if "art_readings" not in rec:
        raise SystemExit("this record was not made with the machines reading the art (art_readings)")
    seconds = float(a.seconds or rec["seconds"]); fps = a.fps; n = int(seconds * fps)
    side = int(rec.get("art_detail", 560)); names = [f"art_{q + 1}" for q in range(len(a.art))]
    art = merge([read_page(p, a.seed, side=side, need=5) for p in a.art], names)
    structures = [_structure(p) for p in a.structures]

    tk = get_toolkit("doodle")
    hook = QueueHook(rec, "+".join(names), 0.0, seconds); hook.wants_vertices = True; hook.machines_look = True; hook.shape = "drawn"
    B = cutout_frames(tk, {"beat": "party", "start": 0.0, "end": seconds}, art, structures, {}, fps, a.seed, 5, False, False, True, hook)
    A = street_frames(tk, rec, pos, art, a.seed, 0.0, seconds, fps, T)
    Dt = town_frames(tk, rec, T, a.seed, 0.0, seconds, fps)
    viewer_tag = WORKERS[a.viewer]

    def viewer_of(f):
        tr = rec["art_track"][min(len(rec["art_track"]) - 1, int(f / fps))][a.viewer]; c = hook._char(tr)
        return c if c is not None else 0
    C = None

    t_start = time.time(); stats = {"frames": 0}

    def frames():
        nonlocal C
        for f in range(n):
            dB = next(B)                                                      # the art world first: it fills the record the first-person view reads
            if C is None:
                C = first_person_frames(tk, art, hook.rec, hook.verts, viewer_of, viewer_tag, a.seed, fps, n)
            dC = next(C)
            while dC is None:
                dC = next(C)
            dA = next(A); dD = next(Dt)
            Wd = Image.new("RGB", (PANEL[0] * 4, PANEL[1]))
            for i, dd in enumerate((dA, dB, dC, dD)):
                Wd.paste(dd.render(dd.specs[-1][0]).convert("RGB").resize(PANEL), (i * PANEL[0], 0))
                release(dd)
            stats["frames"] = f + 1
            if f % (fps * 30) == 0:
                el = time.time() - t_start
                print(f"{f / fps:7.1f}s of {seconds:.0f}s drawn  ({el / 60:5.1f} min so far)", flush=True)
            yield Wd.tobytes()

    pcm, plan = soundtrack(a.song, a.remix, n / fps)
    pcm = pcm[:, : n * 48000 // fps]
    spec = AVSpec(PANEL[0] * 4, PANEL[1], fps, transform=True, qp=a.qp, keyframe_interval=a.keyframe_every,
                  regions=tuple((i * PANEL[0], (i + 1) * PANEL[0]) for i in range(4)),            # each panel moves on its own
                  target_bytes=int(a.target_mb * 1e6) if a.target_mb else None, total_frames=n)
    import pawne_engine.mp4.av_engine as _av
    made = {}
    _mk = _av.make_video_encoder
    _av.make_video_encoder = lambda sp: made.setdefault("enc", _mk(sp))                  # keep hold of the encoder for its readouts
    out = encode_av(a.out, spec, frames(), pcm, frame_count=n, chapters=[(round(s, 2), nm) for nm, s, _ in plan])
    _av.make_video_encoder = _mk
    enc = made.get("enc")
    ql = getattr(enc, "qp_log", []) or [0]
    readout = {"quantizer": {"first": ql[0], "last": ql[-1], "lowest": min(ql), "highest": max(ql), "mean": round(sum(ql) / len(ql), 2)}, "encoder_stats": getattr(enc, "stats", None), "bits_per_panel": dict(zip(["Main Street", "art world", "first person", "town"], getattr(enc, "region_bits", [])))}
    print(json.dumps(readout))
    Path(a.out + ".json").write_text(json.dumps({"seconds": seconds, "frames": n, "fps": fps, "one_pass": True, "soundtrack": plan,
                                                 "structures": a.structures, "art": a.art, "viewer": viewer_tag, "minutes": round((time.time() - t_start) / 60, 1),
                                                 "encoder": "pawne_engine.mp4 (compressing H.264 encoder h264_transform, AAC, MP4 writer)", "qp": a.qp, "keyframe_every": a.keyframe_every, **readout}, indent=1))
    print("written", out)


if __name__ == "__main__":
    main()
