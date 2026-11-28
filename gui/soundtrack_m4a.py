#!/usr/bin/env python3
# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The soundtrack on its own, as an M4A, made only by the engine.

The same soundtrack the film carries: the song read by the engine's own reader, then the remixes its
remix engine makes from it, joined by its own arranger, encoded by its own AAC encoder and written by
its own MP4 writer with one audio track and no video. No outside program.

    python3 gui/soundtrack_m4a.py --song SONG.wav --remix techno:1 house:2 --seconds 1488 --out soundtrack.m4a
    python3 gui/soundtrack_m4a.py --song SONG.wav --remix techno:1 --record queue_run/record.json --out soundtrack.m4a

Run it from the folder that holds pawne_engine/. The song is WAV or MP3, which is what the engine reads.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # the folder that holds pawne_engine/

from pawne_engine.mp4.aac_encoder import AAC_FRAME_SAMPLES, AAC_SAMPLE_RATE, AACLCEncoder
from pawne_engine.mp4.mp4_writer import MP4Writer
from pawne_engine.queues.stream_film import soundtrack


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--song", required=True, help="WAV or MP3 (what the engine reads)")
    ap.add_argument("--remix", nargs="*", default=[], help="style:seed for each remix after the song")
    ap.add_argument("--seconds", type=float, default=None, help="how long the soundtrack runs; the pieces repeat to fill it")
    ap.add_argument("--record", default=None, help="take the length from this record instead")
    ap.add_argument("--crossfade-ms", type=float, default=12.0)
    ap.add_argument("--channels", type=int, default=2, choices=(1, 2))
    ap.add_argument("--max-sfb", type=int, default=40)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    seconds = a.seconds
    if seconds is None and a.record:
        seconds = float(json.loads(Path(a.record).read_text(encoding="utf-8"))["seconds"])
    if seconds is None:
        raise SystemExit("give either --seconds or --record")

    started = time.time()
    print("building the soundtrack: the song, then %d remix%s" % (len(a.remix), "" if len(a.remix) == 1 else "es"), flush=True)
    pcm, plan = soundtrack(a.song, a.remix, seconds, crossfade_ms=a.crossfade_ms)
    for name, start, length in plan:
        print("  %-26s starts %8.2fs, runs %7.2fs" % (name, start, length), flush=True)

    if a.channels == 1:
        pcm = pcm[:1]
    total = pcm.shape[1]
    frames = (total + AAC_FRAME_SAMPLES - 1) // AAC_FRAME_SAMPLES
    encoder = AACLCEncoder(a.channels, a.max_sfb)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    every = max(1, frames // 50)
    with MP4Writer() as writer:
        track = writer.add_aac_track(AAC_SAMPLE_RATE, a.channels, encoder.audio_specific_config)
        writer.set_chapters([(round(start, 2), name) for name, start, _ in plan])
        for i in range(frames):
            begin = i * AAC_FRAME_SAMPLES
            block = []
            for ch in pcm:
                piece = ch[begin:begin + AAC_FRAME_SAMPLES].tolist()
                if len(piece) < AAC_FRAME_SAMPLES:
                    piece.extend([0.0] * (AAC_FRAME_SAMPLES - len(piece)))
                block.append(piece)
            writer.add_sample(track, encoder.encode(block), AAC_FRAME_SAMPLES)
            if i % every == 0:
                done = begin / AAC_SAMPLE_RATE
                print("%8.1fs of %.0fs written  (%5.1f min so far)" % (done, seconds, (time.time() - started) / 60), flush=True)
        path = writer.write(out)

    size = Path(path).stat().st_size
    Path(str(path) + ".json").write_text(json.dumps({
        "seconds": round(total / AAC_SAMPLE_RATE, 3), "aac_frames": frames, "channels": a.channels,
        "sample_rate": AAC_SAMPLE_RATE, "soundtrack": plan, "bytes": size,
        "minutes": round((time.time() - started) / 60, 1),
        "encoder": "pawne_engine.mp4 (AAC-LC encoder, MP4 writer; one audio track, no video)",
    }, indent=1), encoding="utf-8")
    print("written %s  (%.1f MB, %d AAC frames)" % (path, size / 1e6, frames), flush=True)


if __name__ == "__main__":
    sys.exit(main())
