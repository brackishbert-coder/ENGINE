"""Pawn-E Step 4: synchronized AV encoding with project-owned codecs and muxer.

Input: RGB24 frames + planar float PCM. Output: one MP4 containing H.264/AAC.
No external encoders, muxers, or media processes are called.
Video fps is integer; audio is 48kHz, AAC-LC, 1024 samples per access unit.
"""
from __future__ import annotations
import hashlib
import json
import struct
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

from .h264_encoder import H264Encoder, H264PredictiveEncoder
from .h264_motion import MotionEncoder
from .aac_encoder import AACLCEncoder, AAC_FRAME_SAMPLES, AAC_SAMPLE_RATE
from .mp4_writer import MP4Writer

@dataclass(frozen=True)
class AVSpec:
    width: int
    height: int
    fps: int
    channels: int = 2
    max_sfb: int = 40
    keyframe_interval: int | None = None      # default 16 without motion, 120 with motion
    motion: bool = False                      # copy moved blocks of the previous picture (smaller files)
    motion_tolerance: float = 0.0             # 0 = exact copies only; larger = smaller files, small differences
    transform: bool = False                   # owner D66: the compressing encoder (transform, quantizer, CAVLC); see h264_transform.py
    qp: int = 28                              # its quantizer: lower = finer and larger
    regions: tuple | None = None              # column ranges (pixels) that move as one, for its motion search; None = the whole picture
    target_bytes: int | None = None           # rate control: aim the whole video at this many bytes (needs the frame count)
    total_frames: int | None = None

    def __post_init__(self):
        make_video_encoder(self)
        if self.channels not in (1, 2):
            raise ValueError('mono or stereo required')
        if not (1 <= self.max_sfb <= 49):
            raise ValueError('invalid AAC max_sfb')


def make_video_encoder(spec):
    if spec.transform:
        from .h264_transform import TransformEncoder
        return TransformEncoder(spec.width, spec.height, spec.fps, 300 if spec.keyframe_interval is None else spec.keyframe_interval, qp=spec.qp, regions=spec.regions,
                                target_bytes=spec.target_bytes, total_frames=spec.total_frames)
    if spec.motion:
        return MotionEncoder(spec.width, spec.height, spec.fps,
                             120 if spec.keyframe_interval is None else spec.keyframe_interval,
                             tolerance=spec.motion_tolerance)
    return H264PredictiveEncoder(spec.width, spec.height, spec.fps,
                                 16 if spec.keyframe_interval is None else spec.keyframe_interval)


def encode_av(
    output: str | Path,
    spec: AVSpec,
    frames,
    pcm: Sequence[Sequence[float]],
    subtitles: Sequence[tuple] | None = None,
    chapters: Sequence[tuple] | None = None,
    frame_count: int | None = None,
) -> Path:
    """Encode synchronized video/audio from provided sequences.

    subtitles: optional [(start_ms, end_ms, text)] shown as a subtitle track.
    chapters: optional [(start_seconds, title)] written as a chapter list.

    Each frame is width*height*3 RGB24 bytes. PCM is channels x sample_count;
    it must cover at least video duration, with at most one AAC frame of tail.
    Exact endpoints need not coincide: the AAC last-frame padding is explicit.
    Video and audio samples are interleaved by presentation/decoding time.
    """
    if frame_count is None:
        frame_count = len(frames)           # frames may also be any iterator, if frame_count says how many
    if frame_count < 1:
        raise ValueError('at least one frame is needed')
    expected = spec.width * spec.height * 3
    frame_iter = iter(frames)
    if len(pcm) != spec.channels or any(len(ch) != len(pcm[0]) for ch in pcm):
        raise ValueError('PCM must have equal-length per-channel arrays')
    sample_count = len(pcm[0])
    video_audio_samples = frame_count * AAC_SAMPLE_RATE // spec.fps
    if sample_count < video_audio_samples:
        raise ValueError('audio must cover the video duration')
    if sample_count >= video_audio_samples + AAC_FRAME_SAMPLES:
        raise ValueError('audio tail exceeds one AAC frame')
    aac_frames = (sample_count + AAC_FRAME_SAMPLES - 1) // AAC_FRAME_SAMPLES
    if aac_frames < 1:
        raise ValueError('audio must be nonempty')

    video_encoder = make_video_encoder(spec)
    audio_encoder = AACLCEncoder(spec.channels, spec.max_sfb)
    video_source_hash = hashlib.sha256()
    audio_source_hash = hashlib.sha256()
    with MP4Writer() as writer:
        vt = writer.add_h264_track(spec.width, spec.height, spec.fps, video_encoder.sps, video_encoder.pps)
        at = writer.add_aac_track(AAC_SAMPLE_RATE, spec.channels, audio_encoder.audio_specific_config)
        if subtitles:
            xt = writer.add_text_track(1000)
        if chapters:
            writer.set_chapters(chapters)
        vi = ai = 0
        while vi < frame_count or ai < aac_frames:
            # Exact integer comparison: video PTS vi/fps vs audio PTS ai*1024/48000
            video_next = vi < frame_count and (ai == aac_frames or
                vi * AAC_SAMPLE_RATE <= ai * AAC_FRAME_SAMPLES * spec.fps)
            if video_next:
                frame = next(frame_iter)
                if not isinstance(frame, bytes) or len(frame) != expected:
                    raise ValueError(f'invalid RGB24 frame {vi}')
                video_source_hash.update(frame)
                encoded, keyframe = video_encoder.encode_frame(frame)
                writer.add_sample(vt, encoded, 1, keyframe=keyframe)
                vi += 1
            else:
                begin = ai * AAC_FRAME_SAMPLES
                end = begin + AAC_FRAME_SAMPLES
                samples = [(ch[begin:end].tolist() if hasattr(ch, 'tolist') else list(ch[begin:end])) for ch in pcm]
                for ch in samples:
                    if len(ch) < AAC_FRAME_SAMPLES:
                        ch.extend([0.] * (AAC_FRAME_SAMPLES - len(ch)))
                    audio_source_hash.update(struct.pack(f'<{len(ch)}d', *(float(x) for x in ch)))
                writer.add_sample(at, audio_encoder.encode(samples), AAC_FRAME_SAMPLES)
                ai += 1
        if subtitles:
            total_ms = int(round(frame_count * 1000 / spec.fps))
            t = 0
            for start, end, text in sorted(subtitles):
                start, end = max(int(start), t), min(int(end), total_ms)
                if end <= start:
                    continue
                if start > t:
                    writer.add_text_sample(xt, '', start - t)
                writer.add_text_sample(xt, str(text), end - start)
                t = end
            if t < total_ms:
                writer.add_text_sample(xt, '', total_ms - t)
        result = writer.write(output)
    _write_reproducibility_manifest(result, spec, frame_count, sample_count,
                                    video_source_hash.hexdigest(), audio_source_hash.hexdigest(),
                                    len(subtitles or ()), len(chapters or ()))
    return result


def _write_reproducibility_manifest(output, spec, frame_count, sample_count,
                                    video_source_sha256, audio_source_sha256,
                                    subtitle_count, chapter_count):
    """Write a deterministic receipt beside every completed native MP4."""
    output = Path(output)
    manifest = {
        "format": "pawne.reproducibility-manifest.v1",
        "renderer": "pawne_engine.mp4.av_engine.encode_av",
        "output": {"name": output.name, "bytes": output.stat().st_size, "sha256": _file_sha256(output)},
        "video": {"frames": frame_count, "width": spec.width, "height": spec.height,
                  "fps": spec.fps, "rgb24_sha256": video_source_sha256},
        "audio": {"channels": spec.channels, "source_samples_per_channel": sample_count,
                  "encoded_samples_per_channel": ((sample_count + AAC_FRAME_SAMPLES - 1) // AAC_FRAME_SAMPLES) * AAC_FRAME_SAMPLES,
                  "sample_rate": AAC_SAMPLE_RATE, "encoded_pcm_f64le_sha256": audio_source_sha256,
                  "hash_order": "AAC frame, then channel, then sample; final frame includes zero padding"},
        "encoding": asdict(spec),
        "subtitles": subtitle_count,
        "chapters": chapter_count,
    }
    path = output.with_suffix(output.suffix + ".manifest.json")
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _file_sha256(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()
