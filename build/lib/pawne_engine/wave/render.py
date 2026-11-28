"""Run the whole engine: config -> simulation -> GIF, WAV, MP4, events, report."""
import json
import os
import time

import numpy as np

from . import __version__
from .audio import synth, write_wav
from ..director.export import export_gif
from .draw import build_director
from .sim import fingerprint, simulate


def write_mp4(frames, pcm, sample_rate, mp4_path, fps=12, log=print, motion_tolerance=None, subtitles=None, chapters=None):
    """Encode the picture and sound with this package's own H.264, AAC and MP4 code.

    frames: list of (PIL image, duration in milliseconds). Each picture is held
    for its duration at the constant rate fps.
    pcm: int16 array of shape (samples, 2) at sample_rate. It is resampled
    to the AAC encoder's 48000 Hz by linear interpolation, and padded with
    silence after its end.
    No external media tool is used.
    """
    import numpy as np
    from ..mp4.av_engine import AVSpec, encode_av
    from ..mp4.aac_encoder import AAC_SAMPLE_RATE
    if not frames:
        raise ValueError("no frames to encode")
    width, height = frames[0][0].size
    spec = AVSpec(width, height, fps, channels=2, motion=motion_tolerance is not None,
                  motion_tolerance=motion_tolerance or 0.0)
    video = []
    for image, ms in frames:
        count = max(1, round(ms * fps / 1000))
        data = image.convert("RGB").tobytes()
        video.extend([data] * count)
    seconds = len(video) / fps
    samples = int(round(seconds * AAC_SAMPLE_RATE))
    src_t = np.arange(pcm.shape[0]) / sample_rate
    dst_t = np.arange(samples) / AAC_SAMPLE_RATE
    audio = []
    for ch in range(2):
        x = pcm[:, ch].astype(np.float64) / 32767.0
        audio.append(np.interp(dst_t, src_t, x, left=0.0, right=0.0).tolist())
    encode_av(mp4_path, spec, video, audio, subtitles=subtitles or None, chapters=chapters)
    log(f"mp4: {len(video)} pictures at {fps} per second, {seconds:.2f} s, written by the internal encoder")


def run(cfg, log=print, toolkit=None):
    t0 = time.time()
    os.makedirs(cfg.out_dir, exist_ok=True)
    base = os.path.join(cfg.out_dir, cfg.basename)
    paths = {"gif": base + ".gif", "wav": base + ".wav", "mp4": base + ".mp4",
             "events": base + "_events.json", "report": base + "_report.json"}

    sim = simulate(cfg)
    log(f"simulation: {len(sim['strikes'])} wall strikes, {len(sim['drops'])} releases, "
        f"{len(sim['frames'])} pages")

    d, tl = build_director(cfg, sim, toolkit)
    frames = d.frames(check=True)
    problems = sorted(set(d.problems))
    export_gif(frames, paths["gif"])                # the shared-palette GIF export
    gif_ms = sum(ms for _, ms in frames)
    log(f"gif: {len(frames)} frames, {gif_ms / 1000:.2f} s, sheet problems: {problems or 'none'}")

    mix = synth(cfg, sim, tl)
    pcm = write_wav(paths["wav"], mix, cfg.sample_rate)
    log(f"wav: {pcm.shape[0] / cfg.sample_rate:.2f} s stereo {cfg.sample_rate} Hz")

    mp4 = None
    if cfg.make_mp4:
        write_mp4(frames, pcm, cfg.sample_rate, paths["mp4"], fps=cfg.mp4_fps, log=log)
        mp4 = paths["mp4"]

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
