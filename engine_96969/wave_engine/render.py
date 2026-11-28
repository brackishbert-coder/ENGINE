"""Run the whole engine: config -> simulation -> GIF, WAV, MP4, events, report."""
import json
import os
import shutil
import subprocess
import tempfile
import time

import numpy as np

from . import __version__
from .audio import synth, write_wav
from . import pen
from .draw import build_director
from .sim import fingerprint, simulate


def write_mp4(frames, wav_path, mp4_path, ffmpeg="ffmpeg"):
    """Each GIF frame becomes a PNG held for its own delay (concat demuxer),
    resampled to 30 fps, with the WAV as AAC."""
    tmp = tempfile.mkdtemp(prefix="wave_mp4_")
    try:
        lines = []
        for i, (im, ms) in enumerate(frames):
            p = os.path.join(tmp, f"f{i:05d}.png")
            im.save(p)
            lines += [f"file '{p}'", f"duration {ms / 1000:.3f}"]
        lines.append(f"file '{os.path.join(tmp, f'f{len(frames) - 1:05d}.png')}'")
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as f:
            f.write("\n".join(lines) + "\n")
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav_path,
               "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
               "-shortest", "-movflags", "+faststart", mp4_path]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run(cfg, log=print):
    t0 = time.time()
    os.makedirs(cfg.out_dir, exist_ok=True)
    base = os.path.join(cfg.out_dir, cfg.basename)
    paths = {"gif": base + ".gif", "wav": base + ".wav", "mp4": base + ".mp4",
             "events": base + "_events.json", "report": base + "_report.json"}

    sim = simulate(cfg)
    log(f"simulation: {len(sim['strikes'])} wall strikes, {len(sim['drops'])} releases, "
        f"{len(sim['frames'])} pages")

    d, tl = build_director(cfg, sim)
    frames = d.frames(check=True)
    problems = sorted(set(d.problems))
    pen.save(frames, paths["gif"])                  # the shared-palette GIF export
    gif_ms = sum(ms for _, ms in frames)
    log(f"gif: {len(frames)} frames, {gif_ms / 1000:.2f} s, sheet problems: {problems or 'none'}")

    mix = synth(cfg, sim, tl)
    pcm = write_wav(paths["wav"], mix, cfg.sample_rate)
    log(f"wav: {pcm.shape[0] / cfg.sample_rate:.2f} s stereo {cfg.sample_rate} Hz")

    mp4 = None
    if cfg.make_mp4:
        ff = shutil.which("ffmpeg")
        if ff:
            write_mp4(frames, paths["wav"], paths["mp4"], ff)
            mp4 = paths["mp4"]
            log("mp4: written")
        else:
            log("mp4: skipped, ffmpeg not found")

    # ---- checks on what was actually written ------------------------------
    sr = cfg.sample_rate
    off = tl["intro_ms"] / 1000.0
    bar = cfg.bar
    gate_peaks = []
    for g in sim["gates"]:
        a, b = int(round((off + g["start"]) * sr)), int(round((off + g["end"]) * sr))
        gate_peaks.append(int(np.abs(pcm[a:b]).max()) if b > a else 0)
    checks = {
        "releases_on_bar_lines": all(abs(x["t"] / bar - round(x["t"] / bar)) < 1e-6 for x in sim["drops"]),
        "every_release_follows_a_gate": all(any(abs(g["end"] - x["t"]) < 1e-6 for g in sim["gates"])
                                            for x in sim["drops"]),
        "gates_are_digital_silence": all(p == 0 for p in gate_peaks),
        "audio_matches_gif_length": abs(pcm.shape[0] / sr - gif_ms / 1000) < 0.02,
        "ledger_ink_only_grows": all(b >= a for a, b in zip(tl["ledger_budget"], tl["ledger_budget"][1:])),
        "no_sheet_problems": not problems,
        "audio_not_clipped": int(np.abs(pcm).max()) < 32767,
    }
    events = {"strikes": sim["strikes"], "releases": sim["drops"], "gates": sim["gates"],
              "time_origin": "seconds of simulated time; add intro_s for GIF/WAV/MP4 time",
              "intro_s": off}
    with open(paths["events"], "w") as f:
        json.dump(events, f, indent=1)
    report = {
        "engine_version": __version__,
        "config": cfg.to_dict(),
        "fingerprint": fingerprint(sim),
        "counts": {"wall_strikes": len(sim["strikes"]),
                   "charging_strikes": sum(s["charging"] for s in sim["strikes"]),
                   "two_tooth_strikes": sum(s["teeth"] == 2 for s in sim["strikes"]),
                   "releases": len(sim["drops"]), "gates": len(sim["gates"]),
                   "gif_frames": len(frames), "pages": tl["pages"]},
        "timing_s": {"intro": off, "piece": tl["piece_ms"] / 1000, "credits": tl["credits_ms"] / 1000,
                     "gif_total": gif_ms / 1000, "wav_total": pcm.shape[0] / sr},
        "gate_peak_samples": gate_peaks,
        "sheet_problems": [list(p) for p in problems],
        "checks": checks,
        "outputs": {k: v for k, v in paths.items() if k != "mp4" or mp4},
        "listened": False,
        "build_seconds": round(time.time() - t0, 1),
    }
    with open(paths["report"], "w") as f:
        json.dump(report, f, indent=1)
    for k, v in checks.items():
        log(f"check {k}: {'pass' if v else 'FAIL'}")
    return report
