"""Real Doodle Director -> self-owned H.264/AAC/MP4 engine bridge.

The Director supplies rendered timeline frames, not precomputed JSON drawings.
No GIF export/import, FFmpeg, subprocess, or external media encoder is used.
Pillow is needed by the existing original Doodle Director for drawing only.
"""
from __future__ import annotations
import math
from pathlib import Path
from collections.abc import Callable
from .av_engine import AVSpec, encode_av
from .aac_encoder import AAC_SAMPLE_RATE
from .mp4_writer import ascii_path


def _plan(director, fps: int):
    """For each output frame, the index of the timeline spec on screen at that frame's midpoint."""
    from bisect import bisect_right
    if fps < 1 or not director.specs:
        raise ValueError('Director needs a nonempty timeline and positive fps')
    total_ms = sum(duration for _, duration in director.specs)
    if total_ms <= 0:
        raise ValueError('Director duration must be positive')
    count = max(1, round(total_ms * fps / 1000))
    ends, elapsed = [], 0
    for spec, duration in director.specs:
        if duration < 0: raise ValueError('negative Director duration')
        elapsed += duration
        ends.append(elapsed)
    return [min(bisect_right(ends, (2 * k + 1) * 500 / fps), len(ends) - 1) for k in range(count)]


_JOB = None


def _render_job(j):
    director, width, height = _JOB
    from PIL import Image
    image = director.render(director.specs[j][0], check=False).convert('RGB')
    if image.size != (width, height):
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    return image.tobytes()


def director_frame_stream(director, width: int, height: int, fps: int, workers: int = 0):
    """(frame count, iterator of RGB24 frames). Frames are made one at a time, so a long film never sits in memory.
    workers above 1 renders timeline specs in that many extra processes (Linux and macOS)."""
    global _JOB
    plan = _plan(director, fps)
    _JOB = (director, width, height)
    if workers <= 1:
        def gen():
            last, pixels = None, None
            for j in plan:
                if j != last:
                    pixels, last = _render_job(j), j
                yield pixels
        return len(plan), gen()
    import multiprocessing
    from collections import deque

    def gen_parallel():
        pool = multiprocessing.get_context('fork').Pool(workers)
        try:
            unique = list(dict.fromkeys(plan))
            window, nxt, got = deque(), 0, {}
            ahead = 3 * workers
            def fill():
                nonlocal nxt
                while nxt < len(unique) and len(window) < ahead:
                    window.append((unique[nxt], pool.apply_async(_render_job, (unique[nxt],))))
                    nxt += 1
            fill()
            last, pixels = None, None
            for j in plan:
                if j != last:
                    jj, res = window.popleft()
                    pixels, last = res.get(), j
                    fill()
                yield pixels
        finally:
            pool.terminate()
    return len(plan), gen_parallel()


def director_rgb_frames(director, width: int, height: int, fps: int) -> list[bytes]:
    """Every frame as bytes in a list (small films, tests). Long films should use director_frame_stream."""
    return list(director_frame_stream(director, width, height, fps)[1])


def captions_from_director(director):
    """Subtitle cues [(start_ms, end_ms, text)] from specs that are dicts with a 'caption' entry.
    Consecutive specs with the same caption become one cue. Directors whose specs have no captions give []."""
    cues, t = [], 0
    for spec, ms in director.specs:
        text = spec.get('caption') if isinstance(spec, dict) else None
        if text:
            if cues and cues[-1][2] == text and cues[-1][1] == t:
                cues[-1] = (cues[-1][0], t + ms, text)
            else:
                cues.append((t, t + ms, text))
        t += ms
    return cues


def render_director_mp4(director, output: str | Path, fps: int=12, width: int=720,
                        height: int=480, pcm: list[list[float]] | None=None,
                        pcm_provider: Callable[[int],list[list[float]]] | None=None,
                        channels: int=2, max_sfb: int=40,
                        motion_tolerance: float | None=None,
                        subtitles: bool | list | None=None, chapters: list | None=None,
                        workers: int=0) -> Path:
    """Render a real Director timeline with our own AV encoders and MP4 writer.

    Audio PCM must be supplied by the caller. If absent, encode silence. This
    bridge deliberately does not synthesize or interpret seed audio itself.
    """
    output=ascii_path(str(output))
    spec=AVSpec(width,height,fps,channels=channels,max_sfb=max_sfb,
                motion=motion_tolerance is not None,motion_tolerance=motion_tolerance or 0.0)
    count,frames=director_frame_stream(director,width,height,fps,workers)
    n=count*AAC_SAMPLE_RATE//fps
    if pcm is not None and pcm_provider is not None:
        raise ValueError('choose pcm or pcm_provider')
    if pcm_provider is not None:
        pcm=pcm_provider(n)
    if pcm is None:
        pcm=[[0.0]*n for _ in range(channels)]
    cues = captions_from_director(director) if subtitles is True else (subtitles or None)
    return encode_av(output,spec,frames,pcm,subtitles=cues or None,chapters=chapters,frame_count=count)


def render_director_gif(director, output, fps: int=12, width: int=480, height: int=320, colours: int=64):
    """The same frames the MP4 uses, written as a GIF with one shared palette. Returns the path."""
    from PIL import Image
    from ..director.export import export_gif
    output = ascii_path(str(output))
    raw = director_rgb_frames(director, width, height, fps)
    frames = [(Image.frombytes('RGB', (width, height), b), 1000.0 / fps) for b in raw]
    return export_gif(frames, output, colours)
