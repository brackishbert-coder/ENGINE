# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Files and a seed in, one MP4 out, using the engine's own encoders."""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np

from ..director.api import get_town_director  # noqa: F401  (kept so a director name is validated the same way)
from ..director.credits import append_credits
from ..mp4.aac_encoder import AAC_SAMPLE_RATE
from ..mp4.director_bridge import render_director_mp4, captions_from_director
from ..readers.formats import read_audio
from .creative import build_director, plan_creative
from .inputs import Request, inventory
from .structure import build_structure
from .sync import RATE, find_beats, retime, to_48k


def produce(req: Request, log=print) -> dict:
    manifest = inventory(req)
    structure = build_structure(manifest)
    plan = plan_creative(manifest, structure)
    d = build_director(plan, req.toolkit)
    audio = next((f for f in manifest["files"] if f["role"] == "audio"), None)
    pcm, beats, tail = None, [], 0
    source_ms = None
    if audio:
        samples, rate = read_audio(audio["path"])
        pcm = to_48k(samples, rate)
        source_ms = round(pcm.shape[1] * 1000 / RATE)
        beats, _ = find_beats(pcm)
        d = retime(d, source_ms, beats)
        log(f"audio: {source_ms / 1000:.2f} s, {len(beats)} beats found")
    append_credits(d, req.credits, req.credits_ms)
    total_ms = sum(ms for _, ms in d.specs)
    frames = max(1, round(total_ms * req.fps / 1000))
    want = frames * AAC_SAMPLE_RATE // req.fps
    if pcm is None:
        pcm = np.zeros((2, want))
    elif pcm.shape[1] >= want:
        pcm = pcm[:, :want]
    else:
        tail = want - pcm.shape[1]
        pcm = np.pad(pcm, ((0, 0), (0, tail)))
    render_director_mp4(d, req.output, fps=req.fps, width=req.width, height=req.height,
                        pcm=[pcm[0].tolist(), pcm[1].tolist()], channels=2,
                        motion_tolerance=req.motion_tolerance,
                        subtitles=captions_from_director(d) if req.subtitles else None)
    return {"output": str(req.output), "seed": str(req.seed), "fingerprint": manifest["fingerprint"],
            "files": [{k: f[k] for k in ("role", "name", "format", "bytes", "sha256")} for f in manifest["files"]],
            "chapters": len(plan["chapters"]), "arrows": len(structure["edges"]),
            "left_alone": structure["left_alone"], "problems": structure["issues"],
            "pictures_not_interpreted": len(structure["pictures"]),
            "audio_ms": source_ms, "beats": len(beats), "silence_after_audio_samples": int(tail),
            "frames": frames, "fps": req.fps, "size": [req.width, req.height],
            "duration_s": round(frames / req.fps, 3), "plan": plan}


def report_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
