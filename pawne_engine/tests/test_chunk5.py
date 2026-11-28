# HIGH-LEVEL, OUT-OF-SYSTEM WORK
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from pawne_engine.ingest import InputError, Request, build_structure, inventory, plan_creative, produce
from pawne_engine.ingest.sync import RATE, find_beats, retime, to_48k
from pawne_engine.speech import VOICES, Voice, say, voice
from pawne_engine.speech import check as speech_check
from pawne_engine.town.cast import CastError, load_cast
from pawne_engine.town.edit import TownEditError, TownEditor, blank_town, check_town, main as edit_main
from pawne_engine.examples.town_film import make_film

PLAIN = "pawne_engine.director.samples.plain_toolkit"


def files(root: Path):
    sr = 22050
    t = np.arange(sr * 3) / sr
    x = 0.4 * np.sin(2 * np.pi * 220 * t) * np.exp(-9 * (t % 0.5))
    with wave.open(str(root / "a.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    for n, f in (("p.png", "PNG"), ("q.bmp", "BMP"), ("r.jpg", "JPEG")):
        Image.new("RGB", (40 + len(n), 30), (90, 30 * len(n) % 255, 160)).save(root / n, f)
    (root / "s.md").write_text("wake -> coffee -> work\nwork -> home\nplain words -> not graph\n```\nx -> y\n```\n")
    (root / "g.json").write_text(json.dumps({"nodes": ["a", "b"], "edges": [{"from": "a", "to": "b"}], "extra": 1}))
    (root / "note.pdf").write_bytes(b"%PDF-1.4 not a picture")
    return root


class Ingest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.r = files(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def req(self, **kw):
        base = dict(output=str(self.r / "o.mp4"), audio=str(self.r / "a.wav"),
                    structures=(str(self.r / "s.md"), str(self.r / "g.json")),
                    art=(str(self.r / "p.png"), str(self.r / "q.bmp"), str(self.r / "r.jpg")), seed=7, width=96, height=64)
        base.update(kw)
        return Request(**base)

    def test_refusals_are_plain(self):
        for bad, text in ((dict(seed=-1), "seed"), (dict(width=100), "multiples of 16"), (dict(fps=0), "Frames"),
                          (dict(art=(str(self.r / "note.pdf"),)), "BMP, JPEG or PNG"),
                          (dict(audio=str(self.r / "p.png")), "MP3 or WAV"),
                          (dict(audio=str(self.r / "nope.mp3")), "not a file"),
                          (dict(structures=(str(self.r / "s.md"), str(self.r / "s.md"))), "twice"),
                          (dict(output=str(self.r / "o.avi")), ".mp4"),
                          (dict(output=str(self.r / "missing" / "o.mp4")), "does not exist")):
            with self.assertRaises(InputError, msg=text) as c:
                inventory(self.req(**bad))
            self.assertIn(text, str(c.exception))

    def test_inputs_are_never_changed(self):
        before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.r.iterdir()}
        produce(self.req(credits=("Someone",)), log=lambda *_: None)
        after = {name: hashlib.sha256((self.r / name).read_bytes()).hexdigest() for name in before}
        self.assertEqual(before, after)

    def test_structure_reads_only_plain_arrows(self):
        s = build_structure(inventory(self.req()))
        pairs = {(e["from"].split(":")[-1], e["to"].split(":")[-1]) for e in s["edges"]}
        self.assertEqual(pairs, {("wake", "coffee"), ("coffee", "work"), ("work", "home"), ("a", "b")})
        self.assertEqual(len(s["left_alone"]), 1)                      # the prose arrow
        self.assertEqual(len(s["pictures"]), 3)

    def test_plan_follows_seed_and_files(self):
        m7, m8 = inventory(self.req(seed=7)), inventory(self.req(seed=8))
        s = build_structure(m7)
        self.assertEqual(plan_creative(m7, s), plan_creative(m7, s))
        self.assertNotEqual(plan_creative(m7, s)["chapters"], plan_creative(m8, s)["chapters"])

    def test_same_seed_same_file_different_seed_different_file(self):
        a = produce(self.req(), log=lambda *_: None); da = Path(a["output"]).read_bytes()
        Path(a["output"]).unlink()
        produce(self.req(), log=lambda *_: None); self.assertEqual(da, Path(a["output"]).read_bytes())
        Path(a["output"]).unlink()
        produce(self.req(seed=8), log=lambda *_: None); self.assertNotEqual(da, Path(a["output"]).read_bytes())

    def test_runs_without_audio_and_with_another_toolkit(self):
        r = produce(self.req(audio=None, toolkit=PLAIN, credits=("X",), credits_ms=1000), log=lambda *_: None)
        self.assertIsNone(r["audio_ms"]); self.assertGreater(Path(r["output"]).stat().st_size, 1000)

    def test_audio_sets_the_length(self):
        r = produce(self.req(credits=()), log=lambda *_: None)
        self.assertAlmostEqual(r["duration_s"], 3.0, delta=0.1)
        self.assertEqual(r["pictures_not_interpreted"], 3)

    @unittest.skipUnless(shutil.which("ffprobe"), "independent reader unavailable")
    def test_file_reads_back(self):
        r = produce(self.req(credits=("Y",), credits_ms=1000), log=lambda *_: None)
        j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", r["output"]],
                                      capture_output=True, text=True).stdout)
        self.assertEqual(sorted(s["codec_type"] for s in j["streams"]), ["audio", "subtitle", "video"])


class Sync(unittest.TestCase):
    def test_resample_length_and_tone(self):
        sr = 44100; t = np.arange(sr) / sr
        out = to_48k(np.sin(2 * np.pi * 1000 * t)[:, None].astype(np.float32), sr)
        self.assertEqual(out.shape, (2, 48000))
        peak = np.argmax(np.abs(np.fft.rfft(out[0])))
        self.assertAlmostEqual(peak, 1000, delta=1)

    def test_beats_and_retime(self):
        x = np.zeros(RATE * 4); 
        for k in range(8):
            x[k * RATE // 2: k * RATE // 2 + 2400] = 0.8 * np.sin(np.arange(2400) * 0.3)
        beats, _ = find_beats(np.vstack([x, x]))
        self.assertGreaterEqual(len(beats), 6)
        from pawne_engine.director.toolkit import get_toolkit
        d = get_toolkit(PLAIN).Director("t")
        for _ in range(20):
            d.hold(100)
        new = retime(d, 4000, beats)
        self.assertEqual(sum(ms for _, ms in new.specs), 4000)
        self.assertTrue(all(ms >= 1 for _, ms in new.specs))
        with self.assertRaises(ValueError):
            retime(d, 5, beats)


class Speech(unittest.TestCase):
    def test_every_voice_speaks_and_differs(self):
        outs = {n: say("Good morning there.", v)[0] for n, v in VOICES.items()}
        self.assertTrue(all(len(x) > 4000 and np.isfinite(x).all() for x in outs.values()))
        self.assertEqual(len({x.tobytes() for x in outs.values()}), len(VOICES))
        with self.assertRaises(KeyError):
            voice("nobody")
        self.assertEqual(voice("alto", rate=1.3).rate, 1.3)

    def test_controls(self):
        t = "Well, yes. Maybe not?"
        self.assertGreater(len(say(t, Voice(pause=2.0))[0]), len(say(t, Voice(pause=0.5))[0]) + 3000)
        self.assertLess(np.abs(say(t, Voice(volume=0.3))[0]).max(), 0.31)
        self.assertNotEqual(say(t, Voice(whisper=1.0))[0].tobytes(), say(t, Voice())[0].tobytes())
        self.assertNotEqual(say(t, Voice(intonation=0))[0].tobytes(), say(t, Voice(intonation=2))[0].tobytes())
        a, sr = say("One {pause 500} two"); b, _ = say("One two")
        self.assertAlmostEqual((len(a) - len(b)) / sr, 0.5, delta=0.05)

    def test_pronunciations_come_from_the_list(self):
        from pawne_engine.speech import text_to_phonemes
        join = lambda w: " ".join(text_to_phonemes(w))
        self.assertEqual(join("light"), "L AY T")
        self.assertEqual(join("friend"), "F R EH N D")
        self.assertEqual(join("nation"), "N EY SH AH N")
        self.assertEqual(join("lights"), "L AY T S")            # a known word plus an ending
        self.assertEqual(join("walked")[-1], "T")
        self.assertTrue(len(text_to_phonemes("zzyzx glorbled")) > 4)   # unknown words still get spoken by the rules

    def test_loudness_never_passes_the_volume_setting(self):
        for v in (0.3, 0.7, 1.0):
            self.assertLessEqual(float(np.abs(say("Seven small boats, came back.", Voice(volume=v))[0]).max()), v + 1e-6)

    def test_rate_independent_timing(self):
        lo, a = say("Hello there.", Voice()); hi, b = say("Hello there.", Voice(), 44100)
        self.assertAlmostEqual(len(lo) / a, len(hi) / b, delta=0.01)

    def test_listening_sheet_covers_every_voice(self):
        x, rate, cues = speech_check.build(16000)
        self.assertEqual(len(cues), len(VOICES) * len(speech_check.LINES))
        text = speech_check.sheet(cues)
        for n in VOICES:
            self.assertIn(f"{n}:", text)


class TownEditing(unittest.TestCase):
    def test_build_a_town_and_refuse_bad_changes(self):
        ed = TownEditor(blank_town("Pebble Cove", 1600, 1200))
        ed.add_place("Bakery", "shop", 400, 360); ed.add_place("Dock", "park", 1200, 840)
        self.assertEqual(check_town(ed.spec), [])
        with self.assertRaises(TownEditError):
            ed.add_place("Bakery", "shop", 1, 1)
        with self.assertRaises(TownEditError):
            ed.add_place("Odd", "castle", 1, 1)
        with self.assertRaises(TownEditError):
            ed.move_place("Nowhere", 1, 1)
        with self.assertRaises(TownEditError):
            ed.add_road(9, 9, [(1, 1)])
        ed.rename_place("Dock", "Fish Dock"); ed.remove_place("Bakery")
        self.assertIn("at least two places", check_town(ed.spec)[0])

    def test_command_line_round_trip(self):
        with tempfile.TemporaryDirectory() as t:
            f = str(Path(t) / "t.json")
            self.assertEqual(edit_main([f, "new", "Cove", "1600", "1200"]), 0)
            self.assertEqual(edit_main([f, "new", "Cove", "1600", "1200"]), 2)       # will not overwrite
            self.assertEqual(edit_main([f, "add-place", "A", "shop", "400", "360"]), 0)
            self.assertEqual(edit_main([f, "add-place", "B", "home", "1200", "800"]), 0)
            self.assertEqual(edit_main([f, "check"]), 0)
            self.assertEqual(edit_main([f, "add-place", "C", "bad", "1", "1"]), 2)
            self.assertEqual(edit_main([f, "preview", str(Path(t) / "m.png")]), 0)
            self.assertTrue((Path(t) / "m.png").stat().st_size > 500)

    def test_cast_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.json"
            p.write_text(json.dumps({"agents": [{"name": "Moss", "voice": "alto"},
                                                {"name": "Pip", "colour": [1, 2, 3], "voice": {"base": "child", "rate": 1.2}}]}))
            cast = load_cast(p)
            self.assertEqual([a.name for a in cast], ["Moss", "Pip"])
            self.assertEqual(cast[1].voice.rate, 1.2)
            for bad in ({"agents": [{"name": "A"}]}, {"agents": [{"name": "A"}, {"name": "A"}]},
                        {"agents": [{"name": "A"}, {"name": "B", "voice": {"loudness": 3}}]},
                        {"agents": [{"name": "A"}, {"name": "B", "colour": [999, 0, 0]}]}):
                p.write_text(json.dumps(bad))
                with self.assertRaises(CastError):
                    load_cast(p)

    def test_film_with_own_town_and_cast(self):
        with tempfile.TemporaryDirectory() as t:
            ed = TownEditor(blank_town("Cove", 1600, 1200))
            for n, k, x, y in (("A", "shop", 400, 360), ("B", "home", 1200, 800), ("C", "park", 400, 840)):
                ed.add_place(n, k, x, y)
            ed.save(Path(t) / "town.json")
            (Path(t) / "cast.json").write_text(json.dumps({"agents": [{"name": "Moss", "voice": "alto"},
                                                                       {"name": "Rook", "voice": "bass"}]}))
            out = Path(t) / "f.mp4"
            make_film(str(out), seconds=6, fps=12, size=(96, 64), town_path=str(Path(t) / "town.json"),
                      cast=str(Path(t) / "cast.json"), log=lambda *a: None)
            self.assertGreater(out.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
