# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Writes two short pieces from seeds with the engine's music core. Run from the folder that holds pawne_engine/:
python projects/music_demo/build.py"""
import sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent.parent))
from pawne_engine.music import compose, render, write_wav, levels

for name, seed, scale, tempo in (("piece_seed7_minor", 7, "minor", 96.0), ("piece_seed99_dorian", 99, "dorian", 108.0)):
    pcm = render(compose(seed, bars=16, tempo=tempo, scale=scale))
    write_wav(here / f"{name}.wav", pcm)
    print(name, f"{pcm.shape[1] / 48000:.1f} s", levels(pcm))
