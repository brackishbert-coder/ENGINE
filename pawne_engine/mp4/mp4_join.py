# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Join films the engine made into one, with the engine's own writer. No outside program.

Pieces rendered separately (an act at a time, or in parts, several at once on different cores) become one
film: every sample is carried across untouched, so the picture and the sound are the same bytes the
encoder produced. Nothing is re-encoded.

What must agree, or the join is refused in plain words: the picture's size, its timescale, its SPS and PPS;
the sound's rate, channel count and configuration. Every piece after the first must open on a keyframe,
or the join would not decode from that point.

    python3 -m pawne_engine.mp4.mp4_join act_00.mp4 act_01.mp4 ... --out film.mp4
    python3 -m pawne_engine.mp4.mp4_join --list film.mp4
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .mp4_read import Mp4ReadError, read, samples_of
from .mp4_writer import MP4Writer


class JoinError(ValueError):
    pass


def _check(pieces):
    first = pieces[0]
    kinds = {t.kind for t in first.tracks}
    if not kinds:
        raise JoinError("%s has no tracks" % first.path)
    for f in pieces[1:]:
        if {t.kind for t in f.tracks} != kinds:
            raise JoinError("%s has tracks %s but %s has %s; every piece needs the same tracks"
                            % (f.path.name, sorted({t.kind for t in f.tracks}), first.path.name, sorted(kinds)))
    v0, a0 = first.track("video"), first.track("audio")
    for f in pieces[1:]:
        v, a = f.track("video"), f.track("audio")
        if v0 is not None:
            for what, x, y in (("width", v0.width, v.width), ("height", v0.height, v.height),
                               ("timescale", v0.timescale, v.timescale)):
                if x != y:
                    raise JoinError("%s has %s %s, %s has %s; they cannot be joined"
                                    % (first.path.name, what, x, f.path.name, y))
            if (v0.sps, v0.pps) != (v.sps, v.pps):
                raise JoinError("%s and %s were encoded with different H.264 parameter sets; they cannot be joined"
                                % (first.path.name, f.path.name))
        if a0 is not None:
            for what, x, y in (("sample rate", a0.sample_rate, a.sample_rate), ("channel count", a0.channels, a.channels)):
                if x != y:
                    raise JoinError("%s has %s %s, %s has %s; they cannot be joined"
                                    % (first.path.name, what, x, f.path.name, y))
            if a0.asc != a.asc:
                raise JoinError("%s and %s have different audio configurations; they cannot be joined"
                                % (first.path.name, f.path.name))
    for f in pieces[1:]:
        v = f.track("video")
        if v is not None and v.samples and not v.samples[0][3]:
            raise JoinError("%s does not open on a keyframe, so a film joined there would not decode from it"
                            % f.path.name)
    for f in pieces:
        for t in f.tracks:
            if t.kind == "text":
                raise JoinError("%s carries a text track, which this joiner does not move" % f.path.name)
    return v0, a0


def join(paths, out, quiet=False):
    """Write one MP4 holding every piece in the order given. -> (path, how it went)"""
    if len(paths) < 1:
        raise JoinError("give at least one piece to join")
    pieces = []
    for p in paths:
        try:
            pieces.append(read(p))
        except Mp4ReadError as exc:
            raise JoinError("%s could not be read: %s" % (p, exc)) from exc
    video, audio = _check(pieces)

    counts = {"pieces": len(pieces), "video samples": 0, "audio samples": 0, "bytes carried": 0}
    chapters, at_seconds = [], 0.0
    with MP4Writer() as writer:
        vt = writer.add_h264_track(video.width, video.height, video.timescale, video.sps, video.pps) if video else None
        at = writer.add_aac_track(audio.sample_rate, audio.channels, audio.asc) if audio else None
        for f in pieces:
            v, a = f.track("video"), f.track("audio")
            for when, title in f.chapters:
                chapters.append((at_seconds + when, title))
            # the piece's own samples, in presentation order across its tracks, as the engine writes them
            vs = list(samples_of(f.path, v)) if v else []
            as_ = list(samples_of(f.path, a)) if a else []
            vi = ai = 0
            vclock = aclock = 0
            while vi < len(vs) or ai < len(as_):
                take_video = vi < len(vs) and (ai >= len(as_) or
                                               vclock * (a.timescale if a else 1) <= aclock * v.timescale)
                if take_video:
                    data, duration, sync, cts = vs[vi]
                    writer.add_sample(vt, data, duration, keyframe=sync, cts_offset=cts)
                    vclock += duration
                    vi += 1
                    counts["video samples"] += 1
                else:
                    data, duration, sync, cts = as_[ai]
                    writer.add_sample(at, data, duration, keyframe=sync, cts_offset=cts)
                    aclock += duration
                    ai += 1
                    counts["audio samples"] += 1
                counts["bytes carried"] += len(data)
            if v:
                at_seconds += v.duration / v.timescale
            elif a:
                at_seconds += a.duration / a.timescale
            if not quiet:
                print("  carried %s (%d picture, %d sound)" % (f.path.name, len(vs), len(as_)), flush=True)
        if chapters:
            writer.set_chapters(sorted(chapters)[:255])
        path = writer.write(out)

    back = read(path)
    bv, ba = back.track("video"), back.track("audio")
    if video and len(bv.samples) != counts["video samples"]:
        raise JoinError("the joined film has %d picture samples, not the %d carried" % (len(bv.samples), counts["video samples"]))
    if audio and len(ba.samples) != counts["audio samples"]:
        raise JoinError("the joined film has %d sound samples, not the %d carried" % (len(ba.samples), counts["audio samples"]))
    counts["seconds"] = round((bv.duration / bv.timescale) if bv else (ba.duration / ba.timescale), 3)
    counts["bytes"] = Path(path).stat().st_size
    return path, counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pieces", nargs="+", help="the films to join, in order")
    ap.add_argument("--out", help="where the joined film goes")
    ap.add_argument("--list", action="store_true", help="only describe each file and join nothing")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.list:
        for p in a.pieces:
            f = read(p)
            print(p)
            for t in f.tracks:
                extra = ("%dx%d" % (t.width, t.height)) if t.kind == "video" else ("%d channels at %d Hz" % (t.channels, t.sample_rate))
                print("   %-6s %-16s %5d samples, %.3f s%s" % (t.kind, extra, len(t.samples), t.duration / t.timescale,
                                                               "" if t.kind != "video" else ", opens on a keyframe" if t.samples[0][3] else ", does NOT open on a keyframe"))
            if f.chapters:
                print("   chapters: " + ", ".join("%.2fs %s" % c for c in f.chapters))
        return 0
    if not a.out:
        ap.error("--out is needed unless --list is given")
    try:
        path, counts = join(a.pieces, a.out, quiet=a.quiet)
    except (JoinError, Mp4ReadError) as exc:
        print("cannot join: %s" % exc, file=sys.stderr)
        return 1
    print("written %s" % path)
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
