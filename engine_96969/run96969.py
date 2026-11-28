# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The 96969 engine: one mark, three readers, and one rule that adds new engines.

    the mark     one run of the wave engine (wave_engine/). Every reader reads this one run.
    anger        counts force in each bar: charging crests, two-tooth hits and silence gates
    love         asks whether the wave's five phases agree (the order r, from 0 to 1)
    fear         asks how much of the energy hides in the depth strand
    the rule     glyph.py. An engine plays when its key fits all three readings. If no engine
                 fits and love is present, the mismatch becomes a new engine. If no engine fits
                 and love is absent, the bar is a gap and anger and fear are left behind.

Each engine keeps its own clock. That clock runs only while the engine is heard.
Silence gates are exact digital zeros in the output.

Run:      python3 run96969.py                  writes out/96969.wav, out/96969.mp4,
                                               out/96969_report.json and out/96969_ledger.json
          python3 run96969.py preview 10 40    writes single frames into out/
Needs:    numpy, Pillow, and ffmpeg on the PATH.
"""
import json, math, os, subprocess as sp, sys, time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wave_engine import config as WC, sim as WS, audio as WA, pen as dd  # noqa: E402
from wave_engine.audio import write_wav  # noqa: E402
import glyph as G  # noqa: E402

FPS = 12
INTRO = 3.969                                     # seconds of title before the piece
CFG = WC.load(os.path.join(HERE, "configs", "wave_default.json"),
              {"seconds": 88.0, "title": "96969", "subtitle": "one mark, three readings",
               "basename": "96969", "make_mp4": False})
PIECE = CFG.seconds
CRED = 5.0                                        # seconds of credits
TOTAL = INTRO + PIECE + CRED                      # 96.969 s
NFR = int(round(TOTAL * FPS))
SIM = WS.simulate(CFG)
BAR = CFG.bar
LEVELS = G.raw_levels(SIM, CFG, BAR)
OMEGA, LEDGER = G.run_glyph(LEVELS)
NB = len(LEDGER)

# anger, love, fear: how loud each engine's own sound is while it plays
GAINS = {
    "anger engine": (1.0, 0.0, 0.0),
    "love engine": (0.0, 1.0, 0.0),
    "fear engine": (0.0, 0.0, 1.0),
    "anger and love, transmuted": (0.5, 0.85, 0.0),
    "love and fear, transmuted": (0.0, 0.8, 0.8),
    "all three, transmuted": (0.45, 0.7, 0.6),
    "anger and fear, left behind": (0.18, 0.0, 0.18),
    "empty": (0.0, 0.0, 0.0),
}

# the wave's own readings, read live for the picture
C_ = SIM["ctrl"]
CT, CPHI = C_["t"], C_["phi"]
CR = np.abs(np.exp(1j * CPHI).mean(1))


def bar_of(t):
    """bar index for time t (seconds since the piece began); the last partial bar keeps the last bar's engine"""
    return int(min(NB - 1, max(0, t // BAR)))


def gains_at_bar(b):
    return GAINS.get(LEDGER[b]["engine"], (0.0, 0.0, 0.0))


# each engine's own clock: it runs only while that engine is heard
CLOCK = {"love": [0.0], "fear": [0.0]}
for _b in range(NB):
    _a, _l, _f = gains_at_bar(_b)
    CLOCK["love"].append(CLOCK["love"][-1] + (BAR if _l > 0 else 0.0))
    CLOCK["fear"].append(CLOCK["fear"][-1] + (BAR if _f > 0 else 0.0))


def clock(which, t):
    b = bar_of(t)
    a, l, f = gains_at_bar(b)
    on = (l if which == "love" else f) > 0
    frac = min(BAR, t - b * BAR) if t < NB * BAR else (t - (NB - 1) * BAR)
    return CLOCK[which][b] + (frac if on else 0.0)


# ---------------------------------------------------------------- sound
def neutral_sources(sr, seconds):
    """The two sources the love and fear engines play. They are generated, not recorded, so the
    package carries no recordings. Love is a slow chord; fear is swelling low noise."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    chord = sum(np.sin(2 * np.pi * f * t) * (1 + 0.2 * np.sin(2 * np.pi * 0.25 * t + k))
                for k, f in enumerate((220.0, 277.18, 329.63, 440.0))) / 4.0
    env = np.minimum(1.0, t / 4.0)
    love = np.stack([chord, np.roll(chord, int(0.011 * sr))], 1) * env[:, None]
    rng = np.random.default_rng(96969)
    k = int(0.02 * sr)
    low = np.convolve(rng.standard_normal(n), np.ones(k) / k, mode="same")
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / 9.0)
    fear = np.stack([low, np.roll(low, int(0.007 * sr))], 1) * swell[:, None]
    return love, fear


def build_audio():
    sr = CFG.sample_rate
    timeline = {"total_ms": TOTAL * 1000, "intro_ms": INTRO * 1000, "piece_ms": PIECE * 1000,
                "credits_ms": CRED * 1000}
    anger = WA.synth(CFG, SIM, timeline)                        # the wave engine's own sound for this run
    total = anger.shape[0]
    love_src, fear_src = neutral_sources(sr, PIECE + 2 * BAR)
    love_src = love_src / (np.abs(love_src).max() + 1e-9)
    fear_src = fear_src / (np.abs(fear_src).max() + 1e-9)
    love = np.zeros_like(anger); fear = np.zeros_like(anger)
    ga = np.zeros(total); gl = np.zeros(total); gf = np.zeros(total)
    off = int(INTRO * sr)
    for b in range(NB):
        a_, l_, f_ = gains_at_bar(b)
        s0 = off + int(b * BAR * sr)
        s1 = off + int(((b + 1) * BAR if b < NB - 1 else PIECE) * sr)
        n = s1 - s0
        ga[s0:s1], gl[s0:s1], gf[s0:s1] = a_, l_, f_
        if l_ > 0:
            i0 = int(CLOCK["love"][b] * sr)
            love[s0:s1] = love_src[i0:i0 + n]
        if f_ > 0:
            i0 = int(CLOCK["fear"][b] * sr)
            seg = fear_src[i0:i0 + n]
            fear[s0:s0 + len(seg)] = seg
    k = int(0.04 * sr)
    smooth = lambda g: np.convolve(np.pad(g, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]
    ga, gl, gf = smooth(ga), smooth(gl), smooth(gf)
    ga[:off] = 1.0                                              # the intro is the wave engine's voices fading in
    mix = anger * ga[:, None] * 1.0 + love / (np.abs(love).max() + 1e-9) * gl[:, None] * .55 \
        + fear / (np.abs(fear).max() + 1e-9) * gf[:, None] * .6
    # cues: a thump where an engine fits, a bell chord at each new engine, a soft knock at each gap
    t_ = np.arange(int(.5 * sr)) / sr
    thump = np.sin(2 * np.pi * 52 * t_ * np.exp(-t_ * 4)) * np.exp(-t_ * 8)
    bell = lambda f: (np.sin(2 * np.pi * f * t_) + .3 * np.sin(4 * np.pi * f * t_)) * np.exp(-t_ * 4)
    knock = np.sin(2 * np.pi * 180 * t_) * np.exp(-t_ * 30)
    for b, ev in enumerate(LEDGER):
        s0 = off + int(b * BAR * sr)
        if ev["kind"] == "fit":
            mix[s0:s0 + len(t_)] += (thump * .35)[:, None]
        elif ev["kind"] == "new mark":
            for j, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
                a0 = s0 + int(j * .09 * sr)
                mix[a0:a0 + len(t_)] += (bell(f) * .12)[:, None]
        else:
            mix[s0:s0 + len(t_)] += (knock * .1)[:, None]
    mix *= 0.89 / max(1e-9, np.abs(mix).max())
    fade = int(.01 * sr)
    for g in SIM["gates"]:                                      # The Rest: exact zeros
        a, b2 = int(round((INTRO + g["start"]) * sr)), int(round((INTRO + g["end"]) * sr))
        mix[max(0, a - fade):a] *= np.linspace(1, 0, a - max(0, a - fade))[:, None]
        mix[a:b2] = 0.0
    tail = int(1.5 * sr)
    mix[-tail:] *= np.linspace(1, 0, tail)[:, None]
    for g in SIM["gates"]:
        a, b2 = int(round((INTRO + g["start"]) * sr)), int(round((INTRO + g["end"]) * sr))
        mix[a:b2] = 0.0
    return mix


# ---------------------------------------------------------------- picture
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 10)
AMBER, GREENL, INDIGO = (232, 170, 60), (120, 200, 70), (90, 100, 200)
PANELS = {"anger": (16, 296), "love": (252, 296), "fear": (488, 296)}
PW, PH = 216, 122


def glyph_parts():
    """the mark: a drawn glyph, a diagonal and crossbar, a stem, a loop and a tail to the junction"""
    four = [(215, 88), (150, 200), (250, 200)]
    stem = [(222, 96), (212, 214)]
    loop = []
    for k in range(0, 37):
        a = math.radians(80 + k * 9.6)
        loop.append((325 + 70 * math.cos(a), 170 + 82 * math.sin(a)))
    a_end = math.radians(80 + 36 * 9.6)
    tail = [(325 + 70 * math.cos(a_end), 170 + 82 * math.sin(a_end)), (380, 246), (420, 250), (446, 240)]
    return [four, stem, loop, tail]


GPARTS = glyph_parts()


def offset(pts, d):
    out = []
    for i, (x, y) in enumerate(pts):
        x0, y0 = pts[max(0, i - 1)]; x1, y1 = pts[min(len(pts) - 1, i + 1)]
        tx, ty = x1 - x0, y1 - y0
        n = math.hypot(tx, ty) + 1e-9
        out.append((x - ty / n * d, y + tx / n * d))
    return out


def norm_levels(b):
    L = LEDGER[b]["levels"]
    an = min(1.0, L["anger"] / (2 * LEDGER[b]["anger_threshold"]))
    lr = [e["levels"]["love"] for e in LEDGER]; fr = [e["levels"]["fear"] for e in LEDGER]
    lo = (L["love"] - min(lr)) / (max(lr) - min(lr) + 1e-9)
    fe = (L["fear"] - min(fr)) / (max(fr) - min(fr) + 1e-9)
    return an, lo, fe


def caption_for(t, b):
    if t < INTRO:
        return "One mark, three readings: anger, love, fear."
    ev = LEDGER[b]
    obs = ev["obs"]
    heard = ", ".join(n for n, v in zip(("anger", "love", "fear"), obs) if v) or "nothing"
    if ev["kind"] == "fit":
        return f"Bar {b}: read as {heard}. It fits {ev['engine']}."
    if ev["kind"] == "new mark":
        return f"Bar {b}: {heard}. Nothing fits, and love is here: a new engine."
    if ev["engine"] == "empty":
        return f"Bar {b}: nothing reads at all. Empty."
    return f"Bar {b}: {heard}, no love. A gap: anger and fear are left behind."


DIR = dd.Director("96969", "one mark, three readings", seed=96969)


def render(groups, caption, card=None):
    DIR.groups, DIR.order = {}, []
    spec = {"reveal": {}, "offset": {}, "caption": caption, "head": None,
            "camera": {"flip": 0.0, "cut": card is not None}}
    for name, items, frac in groups:
        for it in items:
            it.layer = "sticky"
        DIR.groups[name] = ("sticky", items)
        DIR.order.append(name)
        tot = dd.cost(items)
        spec["reveal"][name] = tot if frac >= 1 else int(tot * frac)
        spec["offset"][name] = (0, 0)
        if frac < 1:
            spec["head"] = name
    if card:
        spec["card"] = card
    return DIR.render(spec, check=False)


def anger_panel(t):
    """the wave's string, its walls, the depth strand and the strikes, at this moment of the run"""
    im = Image.new("RGB", (PW, PH), (0, 0, 0))
    d = ImageDraw.Draw(im)
    i = min(len(SIM["frames"]) - 1, max(0, int(t * 1000 / CFG.frame_ms)))
    f = SIM["frames"][i]
    xs = SIM["x"]
    X = lambda u: 6 + u * (PW - 12)
    yc, half = PH / 2, PH * .38
    d.line([(6, yc - half), (PW - 6, yc - half)], fill=(60, 110, 40))
    d.line([(6, yc + half), (PW - 6, yc + half)], fill=(60, 110, 40))
    d.line([(X(a), yc - half * .55 * g) for a, g in zip(xs, f["g"])], fill=(40, 90, 30), width=1)
    d.line([(X(a), yc - half * h) for a, h in zip(xs, f["h"])], fill=(57, 255, 20), width=2)
    for s in SIM["strikes"]:
        if 0 <= t - s["t"] < .35:
            cx, cy = X(s["x"]), yc - half * s["sign"]
            d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], outline=(250, 220, 60))
    if any(g["start"] <= t < g["end"] for g in SIM["gates"]):
        d.text((6, 4), "The Rest", fill=(255, 120, 60), font=FONT)
    return im


def love_panel(t):
    """five phase arrows, one per dimension, and the order r: how much the phases agree"""
    im = Image.new("RGB", (PW, PH), (0, 0, 0))
    d = ImageDraw.Draw(im)
    j = min(len(CT) - 1, int(np.searchsorted(CT, t)))
    for k in range(CPHI.shape[1]):
        cx, cy = 22 + 40 * k, 40
        a = CPHI[j, k]
        d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], outline=(60, 110, 40))
        d.line([(cx, cy), (cx + 14 * math.cos(a), cy - 14 * math.sin(a))], fill=GREENL, width=2)
    gx0, gx1, gy = 14, PW - 14, 86
    th = LEDGER[bar_of(t)]["love_threshold"]
    d.line([(gx0, gy), (gx1, gy)], fill=(60, 110, 40))
    r = float(CR[j])
    d.rectangle([gx0, gy - 3, gx0 + r * (gx1 - gx0), gy + 3], fill=GREENL)
    xth = gx0 + th * (gx1 - gx0)
    d.line([(xth, gy - 10), (xth, gy + 10)], fill=(150, 150, 150))
    d.text((gx0, 100), f"r {r:.2f}   line {th:.2f}", fill=GREENL, font=FONT)
    return im


def fear_panel(t):
    """a tank filled to the share of energy hidden in the depth strand, with its line and a lamp for fear"""
    im = Image.new("RGB", (PW, PH), (0, 0, 0))
    d = ImageDraw.Draw(im)
    L = LEDGER[bar_of(t)]
    fear, th = L["levels"]["fear"], L["fear_threshold"]
    tx0, tx1, ty0, ty1 = 14, PW - 14, 40, 70
    d.rectangle([tx0, ty0, tx1, ty1], outline=INDIGO)
    fx = tx0 + min(1.0, fear / (2 * th)) * (tx1 - tx0)
    if fx > tx0 + 3:
        d.rectangle([tx0 + 2, ty0 + 2, fx, ty1 - 2], fill=INDIGO)
    xth = (tx0 + tx1) / 2
    d.line([(xth, ty0 - 6), (xth, ty1 + 6)], fill=(200, 200, 200))
    lit = bool(L["obs"][2])
    d.ellipse([14, 80, 24, 90], fill=AMBER if lit else None, outline=AMBER)
    d.text((32, 80), f"fear {fear:.3f}   line {th:.3f}", fill=INDIGO, font=FONT)
    return im


def dim(im, g):
    a = 0.3 + 0.7 * min(1.0, g)
    return Image.blend(Image.new("RGB", im.size, (0, 0, 0)), im, a)


CREDITS = ["96969", "", "Wave engine and sound: an AI collaborator",
           "Readers, rule and picture: the 96969 engine", "Author: [name to be added by the owner]", "",
           "high-level, out-of-system work"]


def frame(k):
    t_all = k / FPS
    if t_all >= INTRO + PIECE:
        return render([], None, card=CREDITS)
    t = max(0.0, t_all - INTRO)
    b = bar_of(t)
    ev = LEDGER[b]
    ga, gl, gf = gains_at_bar(b) if t_all >= INTRO else (1.0, 0.0, 0.0)
    an, lo, fe = norm_levels(b) if t_all >= INTRO else (.5, .5, .5)
    ui = []
    for pi, part in enumerate(GPARTS):
        for col, dlt, lev, nm in ((AMBER, -6, an, "anger"), (GREENL, 0, lo, "love"), (INDIGO, 6, fe, "fear")):
            ui.append(dd.Stroke(f"strand_{nm}{pi}", offset(part, dlt), col, 1.4 + 5.0 * lev, 96969,
                                wobble=.5, step=2.2))
        ui.append(dd.Stroke(f"core{pi}", part, dd.INK, 1.2, 96969, wobble=.3, step=2.2))
    ui += [dd.Label("la", (120, 88), "anger", AMBER, "small", anchor="ra"),
           dd.Label("ll", (300, 74), "love", GREENL, "small", anchor="ma"),
           dd.Label("lf", (410, 196), "fear", INDIGO, "small"),
           dd.Label("bar", (600, 226), f"bar {b}", dd.DIM, "small", anchor="ma")]
    for x, lab in ((PANELS["anger"][0], "anger: the wave"), (PANELS["love"][0], "love: do the phases agree?"),
                   (PANELS["fear"][0], "fear: depth share")):
        ui.append(dd.Label(f"pl{x}", (x, 280), lab, dd.INK, "small"))
    im = render([("ui", ui, min(1.0, t_all / INTRO))], caption_for(t_all, b))
    for name, fn, g in (("anger", anger_panel, ga), ("love", love_panel, gl), ("fear", fear_panel, gf)):
        x, y = PANELS[name]
        p = fn(t)
        im.paste(dim(p, g if t_all >= INTRO else (1.0 if name == "anger" else 0.0)), (x, y))
        d = ImageDraw.Draw(im)
        col = {"anger": AMBER, "love": GREENL, "fear": INDIGO}[name]
        d.rectangle([x - 2, y - 2, x + PW + 1, y + PH + 1], outline=col if g > 0 else (40, 40, 40),
                    width=2 if g > 0 else 1)
    d = ImageDraw.Draw(im)
    # the ledger: engines so far, and gaps
    seen = LEDGER[:b + 1] if t_all >= INTRO else []
    y0 = 78
    d.text((500, y0), "engines", fill=(57, 255, 20), font=FONT); y0 += 14
    for e in OMEGA:
        if e.transmuted and e.born_bar > b:
            continue
        uses = sum(1 for x in seen if x["engine"] == e.name and x["kind"] in ("fit", "new mark"))
        mark = "*" if e.transmuted else " "
        col = (255, 90, 70) if e.transmuted else (57, 255, 20)
        if ev["engine"] == e.name and t_all >= INTRO:
            d.rectangle([496, y0 - 1, 718, y0 + 11], outline=(255, 255, 255))
        d.text((500, y0), f"{mark} {e.name[:31]:31s}{uses:3d}", fill=col, font=FONT); y0 += 13
    gaps = [x for x in seen if x["kind"] == "gap"]
    y0 += 6
    d.text((500, y0), f"gaps: {len(gaps)} (left behind {sum(1 for x in gaps if x['engine'] != 'empty')}, "
                      f"empty {sum(1 for x in gaps if x['engine'] == 'empty')})", fill=(150, 150, 150), font=FONT)
    y0 += 13
    d.text((500, y0), f"new engines: {sum(1 for x in seen if x['kind'] == 'new mark')}   (* = transmuted)",
           fill=(255, 90, 70), font=FONT)
    if t_all >= INTRO:
        L = ev["levels"]
        lines = [f"bar {b} of {NB}   observed (anger, love, fear) = {ev['obs']}",
                 f"anger {L['anger']} / {ev['anger_threshold']:.1f}   love {L['love']:.3f} / "
                 f"{ev['love_threshold']:.3f}   fear {L['fear']:.3f} / {ev['fear_threshold']:.3f}",
                 f"fit set: {'{' + ev['engine'] + '}' if ev['kind'] == 'fit' else 'empty'}",
                 f"own clocks: love {clock('love', t):.1f} s   fear {clock('fear', t):.1f} s   "
                 f"anger = the master clock"]
        for i, s in enumerate(lines):
            d.text((300, 4 + 11 * i), s, fill=(57, 255, 20), font=FONT)
    return im


def main():
    t0 = time.time()
    os.makedirs("out", exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        for s_ in map(float, sys.argv[2:]):
            frame(int(s_ * FPS)).save(f"out/pv_{s_:.0f}.png")
        return 0
    mix = build_audio()
    pcm = write_wav("out/96969.wav", mix, CFG.sample_rate)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x480", "-r", str(FPS),
           "-i", "-", "-i", "out/96969.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
           "-metadata", "comment=HIGH-LEVEL, OUT-OF-SYSTEM WORK", "out/96969.mp4"]
    with sp.Popen(cmd, stdin=sp.PIPE) as enc:
        for k in range(NFR):
            enc.stdin.write(frame(k).convert("RGB").tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("encode failed")
    sr = CFG.sample_rate
    gate_peaks = [int(np.abs(pcm[int(round((INTRO + g["start"]) * sr)):int(round((INTRO + g["end"]) * sr))]).max())
                  for g in SIM["gates"]]
    again = WS.simulate(CFG)
    checks = {"same_config_same_run": WS.fingerprint(again) == WS.fingerprint(SIM),
              "glyph_rule_reproducible": [e["obs"] for e in G.run_glyph(G.raw_levels(again, CFG, BAR))[1]]
              == [e["obs"] for e in LEDGER],
              "every_gate_is_digital_silence": all(p == 0 for p in gate_peaks),
              "new_marks_only_with_love": all(e["obs"][1] == 1 for e in LEDGER if e["kind"] == "new mark"),
              "gaps_only_without_love": all(e["obs"][1] == 0 for e in LEDGER if e["kind"] == "gap"),
              "audio_not_clipped": int(np.abs(pcm).max()) < 32767,
              "length_96_969_s": abs(pcm.shape[0] / sr - 96.969) < 0.01}
    rep = {"title": "96969", "seconds": TOTAL, "fingerprint": WS.fingerprint(SIM), "bars": NB,
           "engines": [{"name": e.name, "triple": e.triple, "born_bar": e.born_bar, "transmuted": e.transmuted}
                       for e in OMEGA],
           "counts": {k: sum(1 for e in LEDGER if e["kind"] == k) for k in ("fit", "new mark", "gap")},
           "gate_peaks": gate_peaks, "checks": checks, "build_seconds": round(time.time() - t0, 1)}
    json.dump(rep, open("out/96969_report.json", "w"), indent=1)
    json.dump(LEDGER, open("out/96969_ledger.json", "w"), indent=1, default=list)
    for k_, v in checks.items():
        print("check", k_, "pass" if v else "FAIL")
    print(json.dumps(rep["counts"]), "engines", [e.name for e in OMEGA])
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
