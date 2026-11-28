# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Dial-by-dial listening check: one voice reads the same lines, and each version changes exactly one dial.

    python3 -m pawne_engine.speech.tweaks --out tweaks [--voice narrator]

Writes tweaks.wav (uncompressed, exactly what the synthesiser makes), tweaks.mp4 (the same audio with each dial's name and
setting on screen) and tweaks.txt (a sheet to mark). Dials stay separate so each can be judged on its own.
"""
import argparse
import sys
import wave
from pathlib import Path

import numpy as np

from . import synth
from .synth import say
from .voices import voice as named_voice

LINES = (
    "Good morning. Is the light on at the yellow house?",
    "Seven small boats came back before the rain, and nobody said a word.",
)
GAP_S = 0.5

# (name, what it does, voice changes, tuning changes)
DIALS = (
    ("as it is now", "the current setting: softer treble, smooth hiss, gentler s", {}, {}),
    ("the earlier setting", "what you heard before: bright treble, stepped hiss, hard s", {},
     {"fric": 0.3, "pre": 0.95, "passes": 2, "ramp": 3, "smooth": 0}),
    ("speed 0.85", "a little slower", {"rate": 0.85}, {}),
    ("speed 0.7", "much slower", {"rate": 0.7}, {}),
    ("pauses 1.8", "longer rests at commas and ends", {"pause": 1.8}, {}),
    ("pitch movement 1.8", "livelier rise and fall", {"intonation": 1.8}, {}),
    ("pitch movement 0.4", "flatter", {"intonation": 0.4}, {}),
    ("breath 0.0", "no breath noise", {"breath": 0.0}, {}),
    ("breath 0.12", "more breath noise", {"breath": 0.12}, {}),
    ("wobble 0.0", "perfectly steady pitch", {"jitter": 0.0}, {}),
    ("wobble 0.02", "more pitch wobble", {"jitter": 0.02}, {}),
    ("s and f sounds 0.45", "stronger hissy consonants", {}, {"fric": 0.45}),
    ("s and f sounds 0.1", "softer hissy consonants", {}, {"fric": 0.1}),
    ("stop bursts 1.8", "sharper p, t and k", {}, {"burst": 1.8}),
    ("stop bursts 0.5", "gentler p, t and k", {}, {"burst": 0.5}),
    ("voice buzz closes quickly 0.01", "brighter, buzzier voice", {}, {"close": 0.01}),
    ("voice buzz closes slowly 0.05", "rounder, darker voice", {}, {"close": 0.05}),
    ("treble lift 0.4", "darker voice", {}, {"pre": 0.4}),
    ("treble lift 0.8", "brighter voice", {}, {"pre": 0.8}),
    ("s onset 3 steps", "s and f start abruptly", {}, {"ramp": 3}),
    ("s onset 9 steps", "s and f fade in slowly", {}, {"ramp": 9}),
    ("head size 0.9", "smaller head, higher vowels", {"tract": 0.9}, {}),
    ("head size 1.1", "larger head, lower vowels", {"tract": 1.1}, {}),
)


def render(voice_name, rate=44100):
    base = named_voice(voice_name)
    parts, cues, t = [], [], 0.0
    gap = np.zeros(int(GAP_S * rate), np.float32)
    saved = dict(synth.TUNE)
    try:
        for name, note, vchg, tchg in DIALS:
            synth.TUNE.clear(); synth.TUNE.update(saved); synth.TUNE.update(tchg)
            v = named_voice(voice_name, **vchg) if vchg else base
            for line in LINES:
                x, sr = say(line, v, rate)
                cues.append((t, t + len(x) / sr, name, note, line))
                parts += [x, gap]
                t += len(x) / sr + GAP_S
    finally:
        synth.TUNE.clear(); synth.TUNE.update(saved)
    return np.concatenate(parts), rate, cues


def sheet(cues, voice_name):
    out = [f"Dial-by-dial listening sheet, voice: {voice_name}. Each version changes one dial from the first one.", ""]
    seen = set()
    for _, _, name, note, _ in cues:
        if name not in seen:
            seen.add(name)
            out.append(f"{name}  ({note})")
            out.append("   better / same / worse: ______   notes: ______")
            out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pawne_engine.speech.tweaks", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="narrator")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args(argv)
    x, rate, cues = render(a.voice)
    stem = Path(a.out)
    with wave.open(str(stem.with_suffix(".wav")), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    stem.with_suffix(".txt").write_text(sheet(cues, a.voice), encoding="ascii")
    if not a.no_video:
        from ..director.toolkit import get_toolkit
        from ..ingest.sync import to_48k
        from ..mp4.director_bridge import render_director_mp4, captions_from_director
        d = get_toolkit("doodle").Director("Dial by dial", seed=1)
        t = 0.0
        for s, e, name, note, line in cues:
            if s > t:
                d.hold(int(round((s - t) * 1000)), "")
            d.state["caption"] = f"{name} - {line}"
            d.hold(int(round((e - s) * 1000)))
            t = e
        d.hold(int(GAP_S * 1000), "")
        fps = 12
        total = sum(ms for _, ms in d.specs)
        pcm = to_48k(x[:, None], rate)
        n = round(total * fps / 1000) * 4000
        pcm = np.pad(pcm, ((0, 0), (0, max(0, n - pcm.shape[1]))))[:, :n]
        render_director_mp4(d, stem.with_suffix(".mp4"), fps=fps, width=480, height=320, motion_tolerance=0, pcm=pcm,
                            subtitles=captions_from_director(d))
    print(f"wrote {stem}.wav, {stem}.txt" + ("" if a.no_video else f", {stem}.mp4"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
