# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The listening check: every ready-made voice reads the same lines, so a person can judge them by ear.

    python3 -m pawne_engine.speech.check --out listen          # writes listen.wav, listen.mp4, listen.txt

The MP4 shows each voice's name and the words on screen with subtitles; the text file is a sheet to mark
as you listen. No measurement can say whether speech is pleasant or clear; that part is for ears.
"""
import argparse
import sys
import wave
from pathlib import Path

import numpy as np

from .synth import say
from .voices import VOICES

LINES = (
    "Good morning. Is the light on at the yellow house?",
    "Seven small boats came back before the rain, and nobody said a word.",
    "Wait. Did you say the bakery opens at five?",
)
GAP_S = 0.6


def build(rate=44100):
    """Return (samples, rate, cues) where cues are (start_s, end_s, voice, line)."""
    parts, cues, t = [], [], 0.0
    gap = np.zeros(int(GAP_S * rate), np.float32)
    for name in sorted(VOICES):
        for line in LINES:
            x, sr = say(line, VOICES[name], rate)
            cues.append((t, t + len(x) / sr, name, line))
            parts += [x, gap]
            t += len(x) / sr + GAP_S
    return np.concatenate(parts), rate, cues


def sheet(cues):
    out = ["Listening sheet. For each voice mark: clear / muddy / wrong word, and note anything odd.", ""]
    for name in sorted(VOICES):
        out.append(f"{name}:")
        for _, _, n, line in cues:
            if n == name:
                out.append(f"   {line}")
        out.append("   clear / muddy / wrong word: ______   notes: ______")
        out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pawne_engine.speech.check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="file name stem; .wav, .mp4 and .txt are written")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args(argv)
    x, rate, cues = build()
    stem = Path(a.out)
    with wave.open(str(stem.with_suffix(".wav")), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    stem.with_suffix(".txt").write_text(sheet(cues), encoding="ascii")
    if not a.no_video:
        from ..director.toolkit import get_toolkit
        from ..ingest.sync import to_48k
        from ..mp4.director_bridge import render_director_mp4, captions_from_director
        tk = get_toolkit("doodle")
        d = tk.Director("Listening check", seed=1)
        t = 0.0
        for s, e, name, line in cues:
            if s > t:
                d.hold(int(round((s - t) * 1000)), "")
            d.state["caption"] = f"{name}: {line}"
            d.hold(int(round((e - s) * 1000)))
            t = e
        d.hold(int(GAP_S * 1000), "")
        fps = 12
        total = sum(ms for _, ms in d.specs)
        pcm = to_48k(x[:, None], rate)
        n = round(total * fps / 1000) * 4000
        pcm = np.pad(pcm, ((0, 0), (0, max(0, n - pcm.shape[1]))))[:, :n]
        render_director_mp4(d, stem.with_suffix(".mp4"), fps=fps, width=480, height=320, motion_tolerance=0,
                            pcm=[pcm[0].tolist(), pcm[1].tolist()], subtitles=captions_from_director(d))
    print(f"wrote {stem}.wav, {stem}.txt" + ("" if a.no_video else f", {stem}.mp4"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
