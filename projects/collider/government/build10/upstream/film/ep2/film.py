# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Episode DBT, the film. Frames from the simulation (sim.pkl): the road map cropped around the camera, five creatures with their
mouths following their own voices, what they carry, the line being said. Film time: title, the forward run (the stack of T grows,
120 seconds a T), the pop (the last 240 seconds played backwards: walkers retrace their steps, and each talk's lines come back in
reverse order), a coda in City Square, credits.
usage: film.py build            -> lines.json, voice.wav, final.wav
       film.py render A B OUT   -> frames A..B to OUT.mp4
       film.py preview s1 s2... -> stills"""
import sys, json, math, pickle, bisect, subprocess as sp
sys.path[:0] = ["/home/claude/film/ep2", "/home/claude/film"]
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageChops
import town as T
FPS = 12; W, H = 720, 480
import os
CODA = json.load(open("coda.json"))["len"] if os.path.exists("coda.json") else 26.0
TITLE, FWD, REV, CRED = 8.0, 1200.0, 240.0, 16.0
T_REV0 = TITLE + FWD; T_CODA0 = T_REV0 + REV; T_CRED0 = T_CODA0 + CODA; TOTAL = T_CRED0 + CRED
KINDS = ["cloud", "nullcheck", "marble", "square", "trash"]
TAGS = ["#io+", "#io-", "#ONE", "#ZRO", "#TRASH"]
COL = {"cloud": (150, 200, 255), "nullcheck": (255, 225, 90), "marble": (200, 140, 255), "square": (110, 255, 120), "trash": (255, 110, 110)}
INK = (57, 255, 20)
S = pickle.load(open("sim2.pkl", "rb"))
POS, FACE, ST, OB, CAM, CONVOS, OBJS = S["pos"], S["face"], S["st"], S["ob"], S["cam"], S["convos"], S["OBJS"]
KN, NR, RECITER = S["kn"], S["NR"], S["reciter"]
NF = POS.shape[1]
Fn = lambda s, b=False: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf" % ("-Bold" if b else ""), s)
FT, FS, FB, FH = Fn(15), Fn(12), Fn(15, True), Fn(64, True)
CODA_LINES = [("World.", 0), ("Physics.", 1), ("e==E", 3), ("e approaches E.", 2), ("Knot.", 4), ("Knot.", 0)]

def coda_phrases():
    """the whole story, phrase by phrase: (what is shown, what is said)"""
    import re
    sys.path.insert(0, "/home/claude/film/ep2")
    EMO = {"\U0001FAE6": " lips ", "\u2764\ufe0f": " red heart ", "\U0001F9E1": " orange heart ", "\U0001F992": " giraffe ", "\U0001F44B": " waving hand ", "\U0001F4AD": " thought bubble ", "\U0001F634": " sleeping face ", "\U0001F6CC": " bed "}
    LET = {"a": "ay", "b": "bee", "e": "ee", "o": "oh", "r": "are", "z": "zee", "O": "oh", "R": "are"}
    def lit(x):
        for k, v in EMO.items(): x = x.replace(k, v)
        x = x.replace("\ufe0f", "").replace("WES.a.SEW", " Wes dot a dot Sew ").replace("eRe", " e R e ")
        x = re.sub(r"[\[\](){}]", " ", x).replace('"', " quote ").replace("'", " quote ").replace("+", " plus ").replace("/", " slash ")
        x = x.replace("-", " dash ").replace(".", " dot ").replace("1", " one ").replace("0", " zero ")
        return " ".join(LET.get(w, w) for w in x.split())
    out = []
    for p in S["coda_phrases"]:
        if p == "(newline)":
            if out and out[-1][0] == "(gap)": continue
            out.append(("(gap)", "gap")); continue
        out.append((p, lit(p)))
    return out

def coda_lines():
    import tts, gen_script as G
    out = []; t = T_CODA0 + 2.0
    tag, kind, var, sp_, pi = G.CAST[RECITER]; tts._lib.espeak_SetVoiceByName(var)
    for disp, speech in coda_phrases():
        x, _ = tts.say(speech, sp_, pi)
        out.append({"t": t, "dur": len(x) / 22050, "spk": RECITER, "text": disp, "op": "recite", "rev": False, "convo": -1, "audio": x}); t += len(x) / 22050 + 1.1
    for txt, si in CODA_LINES:
        tag, kind, var, sp_, pi = G.CAST[si]; tts._lib.espeak_SetVoiceByName(var)
        x, _ = tts.say(G.spoken(txt), sp_, pi)
        out.append({"t": t + 1.0, "dur": len(x) / 22050, "spk": si, "text": txt, "op": "coda", "rev": False, "convo": -1, "audio": x}); t += len(x) / 22050 + 2.2
    return out

def make_coda():
    L = coda_lines(); end = max(l["t"] + l["dur"] for l in L) - T_CODA0 + 3.0
    json.dump({"len": round(end, 1)}, open("coda.json", "w")); print("coda length", round(end, 1))

def film_lines():
    """every spoken line in film time: forward, mirrored for the pop, and the coda"""
    out = []
    for ci, c in enumerate(CONVOS):
        for l in c["lines"]:
            out.append({"t": TITLE + l["t"], "dur": l["dur"], "spk": l["spk"], "text": l["text"], "op": l["op"], "rev": False, "convo": ci, "audio": l["audio"]})
            if l["t"] >= FWD - REV and l["t"] + l["dur"] <= FWD:
                out.append({"t": T_REV0 + (FWD - (l["t"] + l["dur"])), "dur": l["dur"], "spk": l["spk"], "text": l["text"], "op": "pop", "rev": True, "convo": ci, "audio": l["audio"]})
    out += coda_lines()
    return sorted(out, key=lambda l: l["t"])

def build():
    L = film_lines()
    N = int(TOTAL * 22050) + 22050; v = np.zeros(N, np.float32)
    for l in L:
        i = int(l["t"] * 22050); v[i:i + len(l["audio"])] += l["audio"]
    sf.write("voice.wav", v, 22050)
    json.dump([{k: x for k, x in l.items() if k != "audio"} for l in L], open("lines.json", "w"), indent=1)
    from scipy.signal import resample_poly
    v = resample_poly(v, 2, 1); bed, bsr = sf.read("/home/claude/film/ep/bed.wav"); n = int(TOTAL * 44100)
    bed0 = bed.copy(); bed = bed[:n]; v = v[:n]
    while len(bed) < n:                                   # the recording is shorter than the film: bring it round again, crossfaded
        x = int(2 * 44100); add = bed0[:n - len(bed) + x]; fi_ = np.linspace(0, 1, x)[:, None]
        bed = np.concatenate([bed[:-x], bed[-x:] * (1 - fi_) + add[:x] * fi_, add[x:]])
    v = v / max(1e-9, np.abs(v).max()) * .9
    hop = 441; e = np.array([np.abs(v[i:i + hop]).max() for i in range(0, n, hop)])
    e = np.convolve((e > .02).astype(float), np.ones(30) / 30, "same"); duck = np.repeat(1 - .6 * e, hop)[:n]; duck = np.pad(duck, (0, n - len(duck)), constant_values=1)
    out = bed * duck[:, None] * .75 + np.stack([v, v], 1) * .95; out *= .93 / np.abs(out).max()
    f = 2 * 44100; out[:f] *= np.linspace(0, 1, f)[:, None]; out[-f:] *= np.linspace(1, 0, f)[:, None]
    sf.write("final.wav", out, 44100, subtype="PCM_16")
    print("lines", len(L), "seconds", TOTAL, "= %d:%02d" % divmod(int(TOTAL), 60))

# ---------------------------------------------------------------- picture
if len(sys.argv) > 1 and sys.argv[1] not in ("build", "coda"):
    LN = json.load(open("lines.json")); LT = [l["t"] for l in LN]
    voice, vsr = sf.read("voice.wav"); HOP = vsr // FPS
    ENV = np.array([np.sqrt((voice[i:i + HOP] ** 2).mean()) for i in range(0, len(voice) - HOP, HOP)])
    MAP = T.static_map()
    import ron_overlay as RON
    SP = pickle.load(open("sprites.pkl", "rb")); SC = .46
    _cache = {}
    def sprite(kind, m, bl, flip):
        k = (kind, m, bl, flip)
        if k not in _cache:
            im = SP[(kind, m, bl)]; im = im.resize((int(im.width * SC), int(im.height * SC)), Image.LANCZOS)
            if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
            mask = im.convert("L").point(lambda v: 255 if v > 7 else 0)
            _cache[k] = (im, mask)
        return _cache[k]
    rng = np.random.default_rng(9); BLINK = [np.zeros(int(TOTAL * FPS) + 40, bool) for _ in range(5)]
    for c in range(5):
        f = int(rng.integers(10, 40))
        while f < len(BLINK[c]) - 3: BLINK[c][f:f + 2] = True; f += int(rng.integers(24, 70))
    def active(t):
        i = bisect.bisect_right(LT, t) - 1
        while i >= 0 and LT[i] > t - 40:
            l = LN[i]
            if l["t"] <= t < l["t"] + l["dur"] + 1.0: return l
            i -= 1
        return None
    def speaking(t):
        i = bisect.bisect_right(LT, t) - 1
        for j in (i, i - 1):
            if j >= 0 and LN[j]["t"] <= t < LN[j]["t"] + LN[j]["dur"]: return LN[j]
        return None
    from PIL import ImageFont as _IF
    EF = _IF.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109); _ec = {}
    def is_emoji(ch): return ord(ch) >= 0x1F000 or ch in "\u2764"
    def emoji_img(ch):
        if ch not in _ec:
            e = Image.new("RGBA", (136, 128), (0, 0, 0, 0)); ImageDraw.Draw(e).text((0, 0), ch, font=EF, embedded_color=True)
            _ec[ch] = e.resize((17, 16), Image.LANCZOS)
        return _ec[ch]
    def rich(im, x, y, text, col):
        d = ImageDraw.Draw(im)
        for ch in text:
            if ch == "\ufe0f": continue
            if is_emoji(ch): e = emoji_img(ch); im.paste(e, (int(x), int(y) + 1), e); x += 18
            else: d.text((x, y), ch, fill=col, font=FT); x += 9
        return x
    def icon(d, name, x, y, col=(255, 220, 90)):
        w = (col, 2)
        if name == "marble": d.ellipse([x - 7, y - 7, x + 7, y + 7], outline=(200, 140, 255), width=2); d.arc([x - 4, y - 4, x + 4, y + 4], 200, 280, fill=(255, 255, 255))
        elif name == "check": d.rectangle([x - 11, y - 6, x + 11, y + 6], outline=col, width=2); d.line([(x - 7, y), (x + 3, y)], fill=col)
        elif name == "cloud seed": d.ellipse([x - 9, y - 5, x + 9, y + 5], outline=(150, 200, 255), width=2); d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(150, 200, 255))
        elif name == "bone": d.line([(x - 9, y), (x + 9, y)], fill=(240, 240, 240), width=3); [d.ellipse([x + s * 9 - 3, y - 4, x + s * 9 + 3, y + 4], outline=(240, 240, 240)) for s in (-1, 1)]
        elif name == "pants": d.polygon([(x - 8, y - 8), (x + 8, y - 8), (x + 8, y + 8), (x + 2, y + 8), (x, y - 1), (x - 2, y + 8), (x - 8, y + 8)], outline=(90, 150, 255))
        elif name == "car": d.rectangle([x - 10, y - 5, x + 10, y + 3], outline=(255, 90, 60), width=2); [d.ellipse([x + s * 6 - 3, y + 1, x + s * 6 + 3, y + 7], fill=(255, 90, 60)) for s in (-1, 1)]
        elif name == "roller skates": d.line([(x - 8, y - 7), (x - 8, y + 3), (x + 8, y + 3)], fill=(255, 180, 60), width=2); [d.ellipse([x + s * 6 - 2, y + 3, x + s * 6 + 3, y + 8], fill=(255, 180, 60)) for s in (-1, 1)]
        elif name == "pump": d.line([(x - 8, y - 7), (x + 8, y - 7)], fill=(120, 200, 255), width=2); d.line([(x, y - 7), (x, y + 8)], fill=(120, 200, 255), width=3)
        elif name == "spout": d.line([(x - 8, y - 6), (x + 6, y - 6), (x + 6, y + 8)], fill=(120, 200, 255), width=3)
        elif name == "pumpkin": d.ellipse([x - 9, y - 6, x + 9, y + 7], outline=(255, 140, 30), width=2); d.line([(x, y - 7), (x + 2, y - 11)], fill=(60, 200, 60), width=2)

    def world(t, kind, d_im):
        """returns the 720x480 map picture and the camera (cx, cy) plus per-agent screen positions"""
        pass

    def walkers_into(wim, ox, oy, fr):
        """the five walkers drawn into a small window of the map whose top left is (ox, oy)"""
        dw = ImageDraw.Draw(wim)
        for i in range(5):
            sx, sy = POS[i, fr][0] - ox, POS[i, fr][1] - oy
            if not (-60 < sx < wim.width + 60 and -80 < sy < wim.height + 80): continue
            img, mask = sprite(KINDS[i], 0, 0, int(FACE[i, fr]) < 0)
            dw.ellipse([sx - 26, sy - 6, sx + 26, sy + 6], fill=(0, 0, 0))
            px, py = int(sx - img.width / 2), int(sy - img.height * .83)
            wim.paste(img, (px, py), mask); dw.text((sx, py - 14), TAGS[i], fill=COL[KINDS[i]], font=FS, anchor="ma")

    def frame(fi):
        t = fi / FPS
        im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
        if t < TITLE:
            a = min(1, t / 1.5); c = tuple(int(v * a) for v in INK)
            d.text((360, 150), "DBT", fill=c, font=FH, anchor="ma"); d.text((360, 250), "episode one", fill=c, font=FB, anchor="ma")
            d.text((360, 300), "high-level, out-of-system work", fill=tuple(int(v * a * .7) for v in INK), font=FT, anchor="ma"); return im
        if t >= T_CRED0:
            tc = t - T_CRED0
            rows = ["DBT, episode one", "", "pictures, cards and the recording: Wes", "the town: Pawn-E, Indiana, from Wes's index",
                    "walkers: cloud, null check, marble, square, trash monster", "script: grown from the seed of the twenty pictures", "grammar and story text: Wes (grammar one, source one)",
                    "voices: robot speech", "pen: the Doodle Director", "sound: the 96969 engine", "words, map and glue: Claude",
                    "Ron Swansong, the lock game, keys and doors: Wes's design, drawn by Claude", "the sixty pictures: Wes, drawn stroke by stroke by the Doodle Director",
                    "morning lookout: Commander Carrot", "", "high-level, out-of-system work"]
            for i, r in enumerate(rows):
                y = 480 - tc * 36 + i * 28
                if 20 < y < 460: d.text((360, y), r, fill=INK, font=FT, anchor="ma")
            return im
        pos_s = []; coda = T_CODA0 <= t < T_CRED0
        if coda:
            cx, cy = 1230, 1850
            ang = [math.radians(a) for a in (200, 250, 290, 340, 90)]
            R_ = [(cx + 130 * math.cos(a), cy + 100 * math.sin(a)) for a in ang]
            R_[4] = (cx, cy + 70)
            P = [(R_[i][0], R_[i][1]) for i in range(5)]; FACEv = [1 if P[i][0] < cx else -1 for i in range(5)]; walk = [0] * 5; obj = [-1] * 5
            u = None; lab = "Coda"
        else:
            u = (t - TITLE) if t < T_REV0 else FWD - (t - T_REV0)
            f = int(min(NF - 1, max(0, u * FPS))); cx, cy = CAM[f]
            P = [POS[i, f] for i in range(5)]; FACEv = [int(FACE[i, f]) for i in range(5)]; walk = [int(ST[i, f] == 1) for i in range(5)]; obj = [int(OB[i, f]) for i in range(5)]
        x0, y0 = int(cx - 360), int(cy - 240)
        im.paste(MAP.crop((x0, y0, x0 + W, y0 + H)), (0, 0)); d = ImageDraw.Draw(im)
        if coda:
            for r, nm in ((190, "world"), (110, "physics")):
                d.ellipse([360 - r, 240 - r * .75, 360 + r, 240 + r * .75], outline=INK, width=2)
            d.text((360, 240 - 190 * .75 + 4), "world", fill=INK, font=FS, anchor="ma"); d.text((360, 240 - 110 * .75 + 4), "physics", fill=INK, font=FS, anchor="ma")
        sl = speaking(t); ai = int(t * FPS)
        order = sorted(range(5), key=lambda i: P[i][1])
        for i in order:
            sx, sy = P[i][0] - x0, P[i][1] - y0
            if not (-80 < sx < W + 80 and -100 < sy < H + 100): continue
            sp = 0; bounce = 0
            if sl is not None and sl["spk"] == i:
                e = ENV[ai] if ai < len(ENV) else 0; pk = .30
                sp = 0 if e < .1 * pk else (1 if e < .45 * pk else 2); bounce = -int(min(1, e / pk) * 6)
            elif walk[i]: bounce = -int(abs(math.sin(t * 9 + i)) * 5)
            bl = int(BLINK[i][ai]) if ai < len(BLINK[i]) else 0
            img, mask = sprite(KINDS[i], sp, bl, FACEv[i] < 0)
            d.ellipse([sx - 26, sy - 6, sx + 26, sy + 6], fill=(0, 0, 0))
            px, py = int(sx - img.width / 2), int(sy - img.height * .83 + bounce)
            im.paste(img, (px, py), mask)
            d = ImageDraw.Draw(im)
            kf = min(NF - 1, int(max(0, (u if u is not None else NF / FPS) * FPS)))
            d.text((sx, py - 14), "%s %d/%d" % (TAGS[i], KN[i, kf], NR), fill=COL[KINDS[i]], font=FS, anchor="ma")
            if obj[i] >= 0: icon(d, OBJS[obj[i]], sx + 34, py + 8)
        # HUD
        if not coda:
            near = min(T.PLACES, key=lambda p: (p["x"] - cx) ** 2 + (p["y"] - cy) ** 2)
            where = near["name"] if math.hypot(near["x"] - cx, near["y"] - cy) < 330 else ""
            k = 1 + int(min(u, FWD - .01) // 120)
            lab = ("T %d" % k) + (" pops" if t >= T_REV0 else "")
            d.rectangle([0, 0, W, 24], fill=(0, 0, 0)); d.text((12, 5), "DBT  " + lab, fill=(40, 200, 20), font=FS)
            d.text((360, 5), where.replace("Sanitation Department ", ""), fill=INK, font=FS, anchor="ma")
        else:
            d.rectangle([0, 0, W, 24], fill=(0, 0, 0)); d.text((12, 5), "DBT  Coda", fill=(40, 200, 20), font=FS)
        m_, s_ = divmod(int(t), 60); d.text((676, 5), "%02d:%02d" % (m_, s_), fill=(40, 200, 20), font=FS)
        RON.draw(im, u, MAP, x0, y0, W, H, FS, walkers_into)                  # Ron Swansong's move-in; draws nothing before he arrives
        al = active(t)
        if al is not None:
            band = Image.new("RGB", (W, 80), (0, 0, 0)); im.paste(band, (0, H - 80), Image.new("L", (W, 80), 225)); d = ImageDraw.Draw(im)
            c = COL[KINDS[al["spk"]]]; d.text((12, H - 74), TAGS[al["spk"]], fill=c, font=FB)
            if al["op"] == "recite": d.text((100, H - 74), "the whole story, said by %s" % TAGS[al["spk"]], fill=(40, 200, 20), font=FS)
            elif al["op"] == "learn": d.text((100, H - 74), "learned", fill=(40, 200, 20), font=FS)
            txt = ("T pops: " if al["rev"] else "") + al["text"]
            words, rows, cur = txt.split(), [], ""
            for w_ in words:
                if len(cur) + len(w_) + 1 > 52: rows.append(cur); cur = w_
                else: cur = (cur + " " + w_).strip()
            rows.append(cur)
            for j, r in enumerate(rows[:3]): rich(im, 12 + 8 * 8, H - 54 + j * 18, r, INK)
        return im

if __name__ == "__main__":
    if sys.argv[1] == "coda": make_coda(); sys.exit()
    if sys.argv[1] == "build": build(); sys.exit()
    if sys.argv[1] == "preview":
        for k, ts in enumerate(sys.argv[2:]): frame(int(float(ts) * FPS)).save("prev_%d.png" % k)
        sys.exit()
    a, b, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    p = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", out], stdin=sp.PIPE)
    for fi in range(a, b): p.stdin.write(frame(fi).tobytes())
    p.stdin.close(); p.wait()
