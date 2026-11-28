# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import io
import struct
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from pawne_engine.readers import read_image, read_audio, UnsupportedFormat
from pawne_engine.readers.mp3 import read_mp3

FX = Path(__file__).resolve().parent / "fixtures"


def encode(fmt, size=(8, 6)):
    b = io.BytesIO()
    Image.new("RGB", size, (200, 30, 90)).save(b, fmt)
    return b.getvalue()


class Images(unittest.TestCase):
    def test_three_formats_read(self):
        for fmt in ("BMP", "JPEG", "PNG"):
            im = read_image(encode(fmt))
            self.assertEqual((im.mode, im.size), ("RGB", (8, 6)))

    def test_other_formats_refused_in_plain_words(self):
        for fmt in ("GIF", "TIFF", "WEBP"):
            with self.assertRaises(UnsupportedFormat) as c:
                read_image(encode(fmt))
            self.assertIn("Convert it first", str(c.exception))

    def test_reads_from_a_path(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.png"
            p.write_bytes(encode("PNG"))
            self.assertEqual(read_image(p).size, (8, 6))

    def test_name_does_not_decide(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "looks_like.png"
            p.write_bytes(encode("GIF"))
            with self.assertRaises(UnsupportedFormat):
                read_image(p)


class Audio(unittest.TestCase):
    def wav(self, width, data):
        b = io.BytesIO()
        with wave.open(b, "wb") as w:
            w.setnchannels(1); w.setsampwidth(width); w.setframerate(8000); w.writeframes(data)
        return b.getvalue()

    def test_wav_sizes(self):
        x, sr = read_audio(self.wav(2, struct.pack("<hhh", 0, 16384, -32768)))
        self.assertEqual(sr, 8000)
        self.assertEqual(x.shape, (3, 1))
        self.assertAlmostEqual(float(x[1, 0]), 0.5, places=4)
        x, _ = read_audio(self.wav(1, bytes([128, 255, 0])))
        self.assertAlmostEqual(float(x[1, 0]), 127 / 128, places=4)

    def test_float_wav(self):
        pcm = np.array([0.25, -0.5], "<f4").tobytes()
        fmt = struct.pack("<HHIIHH", 3, 1, 8000, 32000, 4, 32)
        body = b"WAVE" + b"fmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(pcm)) + pcm
        x, sr = read_audio(b"RIFF" + struct.pack("<I", len(body)) + body)
        self.assertEqual((sr, x.shape), (8000, (2, 1)))
        self.assertAlmostEqual(float(x[1, 0]), -0.5)

    def test_other_audio_refused(self):
        with self.assertRaises(UnsupportedFormat) as c:
            read_audio(b"OggS" + bytes(100))
        self.assertIn("Convert it first", str(c.exception))
        with self.assertRaises(UnsupportedFormat):
            read_audio(b"\x00\x00\x00\x20ftypM4A " + bytes(100))


class Mp3(unittest.TestCase):
    def test_matches_outside_decoder(self):
        """Fixture: 0.5 s of joint-stereo MP3 at 32000 Hz. The reference came from an outside decoder."""
        x, sr = read_audio(FX / "mix_stereo.mp3")
        z = np.load(FX / "mix_stereo_ref.npz")
        ref = z["ref"].astype(np.float32) / 32767.0
        lag = int(z["lag"])
        n = len(ref) - 200
        self.assertEqual((sr, x.shape[1]), (32000, 2))
        self.assertLess(float(np.abs(x[lag:lag + n] - ref[:n]).max()), 2e-4)

    def test_garbage_is_refused(self):
        with self.assertRaises(UnsupportedFormat):
            read_audio(b"ID3" + bytes(40))


if __name__ == "__main__":
    unittest.main()
