# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Make a short film of a town: walkers, spoken lines, an MP4 file. Nothing outside this package is used.
The picture is always drawn by a director. The default is the bundled Doodle Director; pass your own.

    python3 -m pawne_engine.examples.town_film --out film.mp4 --seconds 30 --seed 314
    python3 -m pawne_engine.examples.town_film --out film.mp4 --director my_director.py
    python3 -m pawne_engine.examples.town_film --out film.mp4 --director mypackage.mod:build_town_director
"""
import argparse
import numpy as np

from pawne_engine.town import load_town, simulate, mix_audio
from pawne_engine.town.sim import DEFAULT_AGENTS
from pawne_engine.town.cast import load_cast
from pawne_engine.speech import SAMPLE_RATE
from pawne_engine.director.api import get_town_director, check_director
from pawne_engine.mp4.director_bridge import director_rgb_frames, captions_from_director, render_director_gif
from pawne_engine.wave.render import write_mp4
from pawne_engine.mp4.mp4_writer import ascii_path


def make_film(out, seconds=30.0, seed=314, fps=12, size=(480, 320), town_path=None, director="doodle",
              credits=None, motion_tolerance=2.0, subtitles=True, gif=None, cast=None, log=print):
    """motion_tolerance: None for the older exact encoder; 0 for exact motion copies; 2 (default) for smaller files.
    subtitles: True adds the speech lines as a subtitle track when the director's specs carry captions.
    gif: a path to also write the same picture as a GIF.
    cast: a path to a cast file (see pawne_engine/town/cast.py); the default walkers are used without one.
    director: a name ("doodle"), a function build_town_director(town, sim, fps=, credits=),
    a path to a .py file defining it, or "package.module:function"."""
    builder = get_town_director(director)
    town = load_town(town_path)
    agents = load_cast(cast) if cast else DEFAULT_AGENTS
    sim = simulate(town, agents=agents, seed=seed, seconds=seconds, fps=fps, speak=True, log=log)
    log(f"{len(sim.conversations)} conversations; run fingerprint {sim.fingerprint()[:16]}")
    d = check_director(builder(town, sim, fps=fps, credits=credits))
    offset = float(getattr(d, "time_offset_s", 0.0))
    mono = mix_audio(sim, offset=offset)
    pcm = np.repeat((np.clip(mono, -1, 1) * 32767).astype("<i2")[:, None], 2, axis=1)
    rgb = director_rgb_frames(d, size[0], size[1], fps)
    from PIL import Image
    frames = [(Image.frombytes("RGB", size, b), 1000.0 / fps) for b in rgb]
    write_mp4(frames, pcm, SAMPLE_RATE, str(ascii_path(out)), fps=fps, log=log,
              motion_tolerance=motion_tolerance,
              subtitles=captions_from_director(d) if subtitles else None)
    if gif:
        render_director_gif(d, gif, fps, size[0], size[1])
    return sim


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True); ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=314); ap.add_argument("--town", default=None)
    ap.add_argument("--director", default="doodle"); ap.add_argument("--gif", default=None); ap.add_argument("--cast", default=None)
    a = ap.parse_args(argv)
    make_film(a.out, a.seconds, a.seed, town_path=a.town, director=a.director, gif=a.gif, cast=a.cast)


if __name__ == "__main__":
    main()
