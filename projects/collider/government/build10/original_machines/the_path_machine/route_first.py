# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Machine two: the route comes first.

Nothing exists but the input environment or legacy Commander Carrot on the sheet. There are no versions waiting. Every choice the Doodle Director
makes opens a new direction, and travelling along it is the move itself, done continuously from 0 to 1:
  isolate  (D103) zoom into the thing it circled until it fills the sheet; the rest slides off and is dropped
  consume  (D100) the strokes of the circled thing taken back along themselves to nothing
  ring     (D99)  one more ring around everything, drawn by the pen
  turn     (warp) the half turn about the circled thing: edge-on at the middle, mirrored at the end
  spiral          a spiral drawn into the circled thing
  combine  (D109) the circled thing moves halfway to its nearest neighbour; overlapping circles can be combined
Each choice: play the circling game on the sheet as it is now, then pick a move with chance (never the same move
twice running, and only moves that make sense for what was circled). Four bars per move, twelve moves, so the
doodle ends in 14 dimensions: the sheet's two plus one per choice.

The object is what the route traces: every state of the doodle, placed at its coordinates (s_1 .. s_k). On the right
each new axis is given its own direction and the traced object is drawn as a projection: a copy of the doodle at
every corner the route turned, joined by the route, coloured by axis. In the last three bars the whole traced object
turns. There is no object before the route; the right panel only ever holds what has been travelled.

The 96969 engine reads the sheet at every beat (sheet.read) and the glyph's own rule gives the bar's verdict.
Measured too: whether consecutive moves commute (same two moves, the other order: how much ink lands in the same
place). Where they don't, the order of the route is part of the object.
"""
import os, sys, math, json, time, subprocess as sp
import numpy as np
from scipy import ndimage as ndi
import sheet as S

SEED = 1110
OPB = 4
NOPS = 12
OPS = ["isolate", "consume", "ring", "turn", "spiral", "combine"]
OPCOL = {"isolate": (255, 90, 90), "consume": (250, 220, 60), "ring": (60, 255, 90), "turn": (60, 200, 255),
         "spiral": (200, 110, 255), "combine": (255, 120, 220)}


def box_sheet(box):
    r0, c0, r1, c1 = box
    lo = S.to_sheet(np.array([c0, r0], float))
    hi = S.to_sheet(np.array([c1, r1], float))
    return lo, hi


def in_box(P, lo, hi, pad=0.04):
    return np.all((P >= lo - pad) & (P <= hi + pad), 1)


def clip_sheet(strokes, lim=1.38):
    out = []
    for s in strokes:
        P = s["pts"]
        k = np.all(np.abs(P) <= lim, 1)
        run = []
        for p, ok in zip(P, k):
            if ok:
                run.append(p)
            else:
                if len(run) >= 2:
                    out.append(dict(s, pts=np.array(run)))
                run = []
        if len(run) >= 2:
            out.append(dict(s, pts=np.array(run)))
    return out


def part(P, frac):
    if frac >= 1:
        return P
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if L[-1] <= 0 or frac <= 0:
        return P[:1]
    cut = L[-1] * frac
    j = int(np.searchsorted(L, cut))
    Q = P[:j].tolist()
    if 0 < j < len(P):
        t = (cut - L[j - 1]) / max(1e-9, L[j] - L[j - 1])
        Q.append((P[j - 1] + t * (P[j] - P[j - 1])).tolist())
    return np.array(Q)


def things(strokes):
    f, _ = S.field(strokes)
    lab, n = ndi.label(ndi.binary_fill_holes(f <= 0))
    return [((s[0].start + s[0].stop) / 2, (s[1].start + s[1].stop) / 2) for s in ndi.find_objects(lab)], f


def apply(op, base, tgt, s, extra):
    """the doodle at distance s along this move's own axis"""
    lo, hi = box_sheet(tgt["box"])
    c = (lo + hi) / 2
    if op == "isolate":
        k = 1 + s * (extra["zoom"] - 1)
        return clip_sheet([dict(st, pts=(st["pts"] - s * c) * k) for st in base])
    if op == "consume":
        out = []
        for st in base:
            if st.get("_hit"):
                P = part(st["pts"], 1 - s)
                if len(P) >= 2 and s < 1:
                    out.append(dict(st, pts=P))
            else:
                out.append(st)
        return out
    if op == "ring":
        P = part(extra["ring"], s)
        return base + ([{"name": "ring", "pts": P, "col": S.CYAN, "w": 2.0}] if len(P) >= 2 else [])
    if op == "turn":
        a = math.pi * s
        return [dict(st, pts=np.c_[c[0] + (st["pts"][:, 0] - c[0]) * math.cos(a), st["pts"][:, 1]]) for st in base]
    if op == "spiral":
        P = part(extra["spiral"], s)
        return base + ([{"name": "spiral", "pts": P, "col": S.YELLOW, "w": 1.8}] if len(P) >= 2 else [])
    if op == "combine":
        v = extra["shift"] * s
        return [dict(st, pts=st["pts"] + v) if st.get("_hit") else st for st in base]
    raise ValueError(op)


def prepare(op, base, tgt):
    """mark the strokes the move acts on, and make what it draws"""
    lo, hi = box_sheet(tgt["box"])
    c = (lo + hi) / 2
    size = max(1e-3, (hi - lo).max())
    hit = lambda st: bool(in_box(st["pts"], lo, hi).mean() > .5) if not tgt.get("closure") else bool(in_box(st["pts"], lo, hi, .08).any())
    base = [dict(st, _hit=hit(st)) for st in base]
    extra = {}
    if op == "isolate":
        extra["zoom"] = min(6.0, 2.2 / size)
    if op == "ring":
        f, _ = S.field(base)
        cs = S.slice_contours(f - 7.0)
        P = max(cs, key=lambda q: len(q[0]))[0] if cs else np.zeros((1, 2))
        extra["ring"] = np.vstack([P, P[:1]])
    if op == "spiral":
        r = max(.08, size / 2)
        th = np.linspace(0, 2.5 * 2 * math.pi, 120)
        rr = r * (1 - th / th[-1] * .92)
        extra["spiral"] = np.c_[c[0] + rr * np.cos(th), c[1] + rr * np.sin(th)]
    if op == "combine":
        cents, _ = things(base)
        cg = S.to_grid(c)[::-1]
        d = [np.linalg.norm(np.array(p) - cg) for p in cents]
        others = [(dd_, p) for dd_, p in zip(d, cents) if dd_ > 3]
        if others:
            dd_, p = min(others)
            extra["shift"] = (S.to_sheet(np.array(p[::-1])) - c) * .5
        else:
            extra["shift"] = np.zeros(2)
    return base, extra


def allowed(op, base, tgt, last):
    if op == last:
        return False
    lo, hi = box_sheet(tgt["box"])
    size = (hi - lo).max()
    if op == "isolate":
        return size < 1.6
    if op == "consume":
        return len(base) > 3
    if op == "combine":
        return len(things(base)[0]) >= 2 and not tgt.get("closure")
    return True


def plan():
    rng = np.random.default_rng(SEED)
    circ = S.Circler(SEED + 1)
    state = [dict(s) for s in S.SOURCE_STROKES]
    moves, last = [], None
    for m in range(NOPS):
        f, _ = S.field(state)
        tgt = circ.play(f)
        if tgt is None:                          # a blank sheet: a nothing. The only move that makes ink from nothing
            tgt = {"box": (S.G // 2 - 20, S.G // 2 - 20, S.G // 2 + 20, S.G // 2 + 20), "letter": -1, "new": False,
                   "among": 0, "stand": 0.0, "nothing": True}
            ok = ["spiral"]
        else:
            ok = [o for o in OPS if allowed(o, state, tgt, last)]
        op = ok[int(rng.integers(len(ok)))]
        base, extra = prepare(op, state, tgt)
        moves.append({"op": op, "base": base, "tgt": tgt, "extra": extra, "options": ok})
        state = [{k: v for k, v in st.items() if k != "_hit"} for st in apply(op, base, tgt, 1.0, extra)]
        last = op
    return moves, state, circ


MOVES, FINAL, CIRC = plan()
TAIL = S.NB - NOPS * OPB                      # bars after the last move: the traced object turns


def state_at(t):
    """piece time -> (move index, s, strokes)"""
    b = t / S.BAR
    m = int(min(NOPS - 1, max(0, b // OPB)))
    s = min(1.0, max(0.0, (b - m * OPB) / OPB))
    if b >= NOPS * OPB:
        return NOPS - 1, 1.0, FINAL
    mv = MOVES[m]
    return m, s, apply(mv["op"], mv["base"], mv["tgt"], s, mv["extra"])


def readings():
    bars = []
    for b in range(S.NB):
        rs = []
        for j in range(S.BEATS):
            _, _, st = state_at((b + (j + 1) / S.BEATS) * S.BAR - 1e-6)
            rs.append(S.read(S.field(st)[0]))
        bars.append(rs)
    return S.glyph(bars)


LEV, OMEGA, LEDGER = readings()


def commute():
    """consecutive moves, the other order: the share of ink that lands in the same place"""
    out = []
    for m in range(NOPS - 1):
        a, b = MOVES[m], MOVES[m + 1]
        start = [{k: v for k, v in st.items() if k != "_hit"} for st in a["base"]]
        ab = S.field([{k: v for k, v in st.items() if k != "_hit"} for st in apply(b["op"], b["base"], b["tgt"], 1, b["extra"])])[0] <= 0
        try:
            b1, e1 = prepare(b["op"], start, b["tgt"])
            mid = [{k: v for k, v in st.items() if k != "_hit"} for st in apply(b["op"], b1, b["tgt"], 1, e1)]
            a1, e2 = prepare(a["op"], mid, a["tgt"])
            ba = S.field([{k: v for k, v in st.items() if k != "_hit"} for st in apply(a["op"], a1, a["tgt"], 1, e2)])[0] <= 0
            iou = float((ab & ba).sum() / max(1, (ab | ba).sum()))
        except Exception as e:
            iou = None
        out.append({"moves": [a["op"], b["op"]], "same_place": iou})
    return out


# ---------------------------------------------------------------- the picture
PG = S.Page(f"route first: {S.SOURCE_NAME}", "each choice, a new direction", seed=1111)
LCX, LCY, LS = 178, 258, 108
RCX, RCY, RL = 535, 258, 68
_rng = np.random.default_rng(7)
DIRS = []
for k in range(NOPS):                          # each new axis: its own direction (Fibonacci sphere, then spread)
    z = 1 - 2 * (k + .5) / NOPS
    r = math.sqrt(1 - z * z)
    a = k * math.pi * (3 - math.sqrt(5))
    DIRS.append(np.array([r * math.cos(a), r * math.sin(a), z]))
DIRS = np.array(DIRS)
CORNERS3 = np.vstack([np.zeros(3), np.cumsum(DIRS, 0)])
CEN3 = (CORNERS3.max(0) + CORNERS3.min(0)) / 2
THUMBS = [[dict(s) for s in S.SOURCE_STROKES]] + [None] * NOPS


def corner_state(m):
    if THUMBS[m] is None:
        THUMBS[m] = [{k: v for k, v in st.items() if k != "_hit"} for st in
                     apply(MOVES[m - 1]["op"], MOVES[m - 1]["base"], MOVES[m - 1]["tgt"], 1.0, MOVES[m - 1]["extra"])]
    return THUMBS[m]


def proj(X, yaw, pitch):
    X = (np.atleast_2d(X) - CEN3)
    x, y, z = X[:, 0], X[:, 1], X[:, 2]
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    y, z = y * math.cos(pitch) - z * math.sin(pitch), y * math.sin(pitch) + z * math.cos(pitch)
    f = 7.0 / (7.0 + z)
    return np.stack([RCX + x * f * RL, RCY + y * f * RL * .85], 1), f


def thumb(strokes, at, sc, name, dimf=.85):
    items = []
    for k, st in enumerate(strokes):
        P = st["pts"][::2] if len(st["pts"]) > 6 else st["pts"]
        if len(P) < 2:
            continue
        Q = S.sheet_to_page(P, at[0], at[1], sc)
        items.append(S.S_(f"{name}.{k}", Q, tuple(int(v * dimf) for v in st["col"]), .8, .08))
    return items


def traced_items(m, s, yaw, pitch):
    items = []
    pos = CORNERS3[m] + DIRS[m] * s
    pts = np.vstack([CORNERS3[:m + 1], pos[None]])
    P2, f = proj(pts, yaw, pitch)
    for j in range(len(P2) - 1):
        items.append(S.S_(f"r{j}", [P2[j], P2[j + 1]], OPCOL[MOVES[j]["op"]], 2.0, .1))
    for j in range(m + 1):
        st = corner_state(j)
        items += thumb(st, P2[j], 16 * f[j], f"c{j}")
    _, _, now = state_at_cache.get(m, (None, None, None)) if False else (None, None, None)
    return items, P2[-1], f[-1]


state_at_cache = {}


def sheet_items(st):
    items = [S.S_("frame", [(LCX - 1.4 * LS, LCY - 1.4 * LS), (LCX + 1.4 * LS, LCY - 1.4 * LS), (LCX + 1.4 * LS, LCY + 1.4 * LS),
                            (LCX - 1.4 * LS, LCY + 1.4 * LS), (LCX - 1.4 * LS, LCY - 1.4 * LS)], S.GHOST, 1.0, .2)]
    for k, s_ in enumerate(st):
        if len(s_["pts"]) >= 2:
            items.append(S.S_(f"s{k}.{s_['name']}", S.sheet_to_page(s_["pts"], LCX, LCY, LS), s_["col"], max(1.2, min(3.0, s_["w"])), .3))
    return items


def circle_items(tgt):
    r0, c0, r1, c1 = tgt["box"]
    p0 = S.sheet_to_page(S.to_sheet(np.array([[c0, r0], [c1, r1]], float)), LCX, LCY, LS)
    cx, cy = p0.mean(0)
    rx, ry = abs(p0[1, 0] - p0[0, 0]) / 2 + 8, abs(p0[1, 1] - p0[0, 1]) / 2 + 8
    return [S.S_("circle", S.dd.ell(cx, cy, rx, ry, -20, 330, n=40), (250, 220, 60), 1.6, .5)]


def frame(k):
    t_all = k / S.FPS
    t = t_all - S.INTRO
    if t_all >= S.INTRO + S.R.PIECE:
        return PG.render([], None, card=S.credits("route first", "each choice, a new direction",
                                                    ["moves, tracing, readers: Claude"]))
    if t < 0:
        img = PG.render([("sh", sheet_items(S.SOURCE_STROKES), min(1, t_all / 3.0))],
                        "The source environment on the sheet. Nothing is added before the director moves.")
        return img
    m, s, st = state_at(t)
    b = int(min(S.NB - 1, t // S.BAR))
    tail = t / S.BAR - NOPS * OPB
    yaw = .25 + .08 * t + (max(0, tail) ** 2) * .35
    pitch = -.25 + .3 * math.sin(.05 * t) + (max(0, tail) * .5 if tail > 0 else 0)
    ti, here, fh = traced_items(m, s, yaw, pitch)
    groups = [("tr", ti, 1.0), ("now", thumb(st, here, 16 * fh, "now", 1.0), 1.0), ("sh", sheet_items(st), 1.0),
              ("led", S.ledger_strip(LEDGER, b + 1), 1.0)]
    mv = MOVES[m]
    if tail < 0 and s < .14:
        groups.append(("circ", circle_items(mv["tgt"]), min(1, s / .05)))
    ev = LEDGER[b]
    N = 2 + m + (1 if s > 0 else 0)
    if tail >= 0:
        cap = f"Bar {b}: the route is done. The traced object, {2 + NOPS} dimensions, turns. {ev['kind']}."
    else:
        tg = mv["tgt"]
        what = "a blank sheet, a nothing" if tg.get("nothing") else f"circled L{tg['letter']}{' (new)' if tg['new'] else ''}"
        cap = f"Bar {b}: {what}; {mv['op']}, axis {m + 1}, N = {2 + m + 1}. {ev['kind']}."
    img = PG.render(groups, cap)
    r = S.read(S.field(st)[0])
    L = ev["levels"]
    S.bench(img, [f"N = {2 + m + 1} (2 + {m + 1} chosen)  move {m + 1}/{NOPS}: {mv['op']}  s = {s:.2f}",
                  f"options it had: {', '.join(mv['options'])}",
                  f"this sheet: corners {r['corners']} walls {r['walls']} closures {r['closures']} hidden {r['fear']:.2f}",
                  f"bar {b}: anger {L['anger']:.1f}/{ev['anger_threshold']:.1f} love {L['love']:.2f}/{ev['love_threshold']:.2f} fear {L['fear']:.2f}/{ev['fear_threshold']:.2f}",
                  f"obs {tuple(ev['obs'])}  {ev['kind']}: {ev['engine']}"])
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    d.text((40, 92), "the sheet, now", fill=S.DIM, font=S.FONT)
    d.text((410, 396), "the object the route has traced", fill=S.DIM, font=S.FONT)
    for j, op in enumerate(OPS):
        d.text((372 + j * 56, 106), op, fill=OPCOL[op], font=S.FONT)
    return img


def report():
    cnt = {k: sum(1 for e in LEDGER if e["kind"] == k) for k in ("fit", "new mark", "gap")}
    clean = lambda tg: {k: (list(v) if isinstance(v, tuple) else (float(v) if hasattr(v, "dtype") else v)) for k, v in tg.items()}
    rep = {"title": "route first", "marking": "HIGH-LEVEL, OUT-OF-SYSTEM WORK", "seed": SEED, "source": S.SOURCE_NAME, "source_description": S.SOURCE_DESCRIPTION, "dimensions_at_end": 2 + NOPS,
           "moves": [{"bar": m * OPB, "op": mv["op"], "options": mv["options"], "circle": clean(mv["tgt"]),
                      "strokes_after": len(corner_state(m + 1))} for m, mv in enumerate(MOVES)],
           "commute": commute(), "ledger": LEDGER, "counts": cnt,
           "engines": [{"name": e.name, "triple": e.triple, "born_bar": e.born_bar} for e in OMEGA], "letters": len(CIRC.letters),
           "final_reading": S.read(S.field(FINAL)[0])}
    json.dump(rep, open(f"out/route_first_{S.SOURCE_NAME}_report.json", "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    return rep


def main():
    t0 = time.time()
    os.makedirs("out", exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        for s_ in map(float, sys.argv[2:]):
            frame(int(s_ * S.FPS)).save(f"out/rf_pv_{s_:.0f}.png")
        return
    S.sound(LEDGER, f"out/route_first_{S.SOURCE_NAME}.wav")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x480", "-r", str(S.FPS), "-i", "-",
           "-i", f"out/route_first_{S.SOURCE_NAME}.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
           "-metadata", "comment=HIGH-LEVEL, OUT-OF-SYSTEM WORK", f"out/route_first_{S.SOURCE_NAME}.mp4"]
    with sp.Popen(cmd, stdin=sp.PIPE) as enc:
        for k in range(S.NFR):
            enc.stdin.write(frame(k).convert("RGB").tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("encode failed")
    report()
    print("done", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
