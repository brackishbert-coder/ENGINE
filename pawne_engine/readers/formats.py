# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Sniff what a file really is (from its first bytes, not its name) and read it, or refuse in plain words."""
import io
import struct
import wave
from pathlib import Path

import numpy as np

from .mp3 import read_mp3, Mp3Error

IMAGE_FORMATS = ("BMP", "JPEG", "PNG")
AUDIO_FORMATS = ("WAV", "MP3")


class UnsupportedFormat(ValueError):
    pass


def _bytes(source):
    if isinstance(source, (bytes, bytearray, memoryview)):
        return bytes(source)
    return Path(source).read_bytes()


def sniff(data):
    """Return one of BMP, JPEG, PNG, WAV, MP3, or None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if data[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if data[:2] == b"BM":
        return "BMP"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "WAV"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "MP3"
    return None


def _refuse(kind, got, allowed):
    what = got or "an unknown format"
    raise UnsupportedFormat(f"This engine reads {kind} as {', '.join(allowed)}; this file is {what}. "
                            f"Convert it first.")


def read_image(source):
    """Return a Pillow RGB image from BMP, JPEG or PNG bytes or a file path."""
    from PIL import Image
    data = _bytes(source)
    kind = sniff(data)
    if kind not in IMAGE_FORMATS:
        _refuse("images", kind, IMAGE_FORMATS)
    im = Image.open(io.BytesIO(data))
    if im.format != kind:
        _refuse("images", im.format, IMAGE_FORMATS)
    from PIL import ImageOps
    return ImageOps.exif_transpose(im).convert("RGB")             # a phone photo stores its turn in a tag: stand it up the way it was taken


def _read_wav(data):
    try:
        with wave.open(io.BytesIO(data)) as w:
            ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(n)
        if width == 1:
            x = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128.0) / 128.0
        elif width == 2:
            x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0
        elif width == 3:
            b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
            v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
            v = np.where(v & 0x800000, v - 0x1000000, v)
            x = v.astype(np.float32) / 8388608.0
        elif width == 4:
            x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648.0
        else:
            raise UnsupportedFormat("unusual WAV sample size")
        return x.reshape(-1, ch), rate
    except wave.Error:
        pass
    # float WAV (format tag 3) is refused by the standard library; read it by hand
    pos, fmt, pcm = 12, None, None
    while pos + 8 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif tag == b"data":
            pcm = body
        pos += 8 + size + (size & 1)
    if not fmt or pcm is None or fmt[0] != 3 or fmt[5] not in (32, 64):
        raise UnsupportedFormat("This WAV file is not plain PCM or float; convert it first.")
    dt = "<f4" if fmt[5] == 32 else "<f8"
    x = np.frombuffer(pcm[: len(pcm) // (fmt[5] // 8) * (fmt[5] // 8)], dt).astype(np.float32)
    return x.reshape(-1, fmt[1]), fmt[2]


def read_audio(source):
    """Return (float32 samples shaped (frames, channels) in -1..1, sample rate) from WAV or MP3."""
    data = _bytes(source)
    kind = sniff(data)
    if kind == "WAV":
        return _read_wav(data)
    if kind == "MP3":
        try:
            return read_mp3(data)
        except Mp3Error as exc:
            raise UnsupportedFormat(f"This MP3 could not be read ({exc}); convert it first.") from exc
    _refuse("audio", kind, AUDIO_FORMATS)
