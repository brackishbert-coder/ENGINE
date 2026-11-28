# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Machine one: the object comes first.

Sixteen versions of the input environment or legacy Commander Carrot exist before anything moves. Each is a composition by the Doodle Director:
four of its moves, each either made or not, in a fixed order:
  axis 1  isolate   (D103) lift out the one thing the director circled, magnify it to fill the sheet, drop the rest
  axis 2  consume   (D100) every stroke taken back along itself to half its length
  axis 3  ring      (D99)  one more ring around everything: the outline of all the ink, drawn around it
  axis 4  turn      (warp) the half turn: mirrored, as he came home from the dimensions
The sixteen sit at the corners of a 4-cube (a tesseract). Stacked that way they are one object in six dimensions:
the sheet's two, plus the four axes. Between the corners the object is the loft of the versions' signed distance
fields (multilinear in the four axes). Every frame on the left is the exact slice of that object at the director's
point: the zero level of the field there. Nothing is faded; pieces pinch, break and join because the slice does.

The director's choices are the route. Each bar it plays the circling game on the slice in front of it, commits to an
intention about the thing it circled (keep it, grow it, or let it go, picked with chance; D106: an intention, not a
statement), and moves one third of the way along the one axis that best serves that intention. It does not go
straight back the way it came unless there is no other way.

The 96969 engine reads the slice at every beat (sheet.read) and the glyph's own rule gives the bar's verdict.
For comparison the straight line between the same two points is read too: two routes, same ends.
"""
import os, sys, math, json, time, itertools, subprocess as sp
import numpy as np
import sheet as S

SEED = 110
AX = ["isolate", "consume", "ring", "turn"]
K = 4
CORN = list(itertools.product((0, 1), repeat=K))
STEP = 1 / 3


# ---------------------------------------------------------------- the four moves on strokes
def clip_to_box(strokes, box):
    r0, c0, r1, c1 = box
    lo = S.to_sheet(np.array([c0, r0]) - 1.5)
    hi = S.to_sheet(np.array([c1, r1]) + 1.5)
    out = []
    for s in strokes:
        P = s["pts"]
        inn = np.all((P >= lo) & (P <= hi), 1)
        run = []
        for p, k in zip(P, inn):
            if k:
                run.append(p)
            elif len(run) >= 2:
                out.append(dict(s, pts=np.array(run))); run = []
            else:
                run = []
        if len(run) >= 2:
            out.append(dict(s, pts=np.array(run)))
    return out, (lo + hi) / 2, (hi - lo).max()


def isolate(strokes, box):
    kept, c, size = clip_to_box(strokes, box)
    k = 2.2 / max(size, 1e-6)
    return [dict(s, pts=(s["pts"] - c) * k, w=s["w"] * min(2.0, k)) for s in kept]


def consume(strokes, frac=0.5):
    out = []
    for s in strokes:
        P = s["pts"]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        if L[-1] <= 0:
            continue
        cut = L[-1] * frac
        j = np.searchsorted(L, cut)
        Q = P[:j].tolist()
        if j < len(P) and j > 0:
            t = (cut - L[j - 1]) / max(1e-9, L[j] - L[j - 1])
            Q.append((P[j - 1] + t * (P[j] - P[j - 1])).tolist())
        if len(Q) >= 2:
            out.append(dict(s, pts=np.array(Q)))
    return out


def ring(strokes, gap=7.0):
    f, _ = S.field(strokes)
    cs = S.slice_contours(f - gap)
    if not cs:
        return strokes
    P = max(cs, key=lambda c: len(c[0]))[0]
    return strokes + [{"name": "ring", "pts": np.vstack([P, P[:1]]), "col": S.CYAN, "w": 2.0}]


def turn(strokes):
    return [dict(s, pts=s["pts"] * np.array([-1.0, 1.0])) for s in strokes]


CIRC = S.Circler(SEED)
F0, _ = S.field(S.SOURCE_STROKES)
FIRST = CIRC.play(F0)                     # the circle the isolate axis lifts out


def version(bits):
    st = [dict(s) for s in S.SOURCE_STROKES]
    if bits[0]:
        st = isolate(st, FIRST["box"])
    if bits[1]:
        st = consume(st)
    if bits[2]:
        st = ring(st)
    if bits[3]:
        st = turn(st)
    return st


VERS = {c: version(c) for c in CORN}
FIELDS = {c: S.field(VERS[c]) for c in CORN}
FSTACK = np.stack([FIELDS[c][0] for c in CORN])
CSTACK = np.stack([FIELDS[c][1] for c in CORN])
CB = np.array(CORN, float)


def at(u):
    """the slice of the six-dimensional object at u in [0,1]^4: field and colour"""
    u = np.asarray(u, float)
    w = np.prod(np.where(CB > 0, u, 1 - u), axis=1)
    return np.tensordot(w, FSTACK, 1), np.tensordot(w, CSTACK, 1)


# ---------------------------------------------------------------- the director's route
INTENT = ["keep it", "grow it", "let it go"]


def plan():
    rng = np.random.default_rng(SEED + 1)
    circ = S.Circler(SEED + 2)
    circ.letters = list(CIRC.letters)
    lat = np.zeros(K, int)
    route, choices = [lat.copy()], []
    last = None
    for b in range(S.NB):
        f, _ = at(lat / 3)
        c = circ.play(f)
        intent = int(rng.integers(3))
        m0 = S.box_ink(f, c["box"]) if c else 0.0
        moves = []
        for a in range(K):
            for d in (+1, -1):
                nl = lat.copy(); nl[a] += d
                if nl[a] < 0 or nl[a] > 3:
                    continue
                back = last is not None and last == (a, -d)
                m1 = S.box_ink(at(nl / 3)[0], c["box"]) if c else 0.0
                sc = {0: -abs(m1 - m0), 1: m1 - m0, 2: m0 - m1}[intent]
                moves.append((sc - (1e6 if back else 0), a, d, m1))
        best = max(m[0] for m in moves)
        span = max(1.0, max(m[0] for m in moves if m[0] > -1e5) - min(m[0] for m in moves if m[0] > -1e5))
        near = [m for m in moves if m[0] >= best - 0.05 * span]
        sc, a, d, m1 = near[int(rng.integers(len(near)))]
        lat[a] += d
        last = (a, d)
        route.append(lat.copy())
        choices.append({"bar": b, "circle": c and {k: (list(v) if isinstance(v, tuple) else v) for k, v in c.items()},
                        "intent": INTENT[intent], "axis": AX[a], "dir": d, "ink_before": m0, "ink_after": m1,
                        "ties": len(near), "to": (lat / 3).tolist()})
    return np.array(route) / 3, choices, circ


ROUTE, CHOICES, CIRC2 = plan()


def ease(x):
    return x * x * (3 - 2 * x)


def u_at(t):
    """route point at piece time t (seconds from the first bar)"""
    b = int(min(S.NB - 1, max(0, t // S.BAR)))
    x = min(1.0, max(0.0, (t - b * S.BAR) / S.BAR))
    return ROUTE[b] + (ROUTE[b + 1] - ROUTE[b]) * ease(x), b, x


def readings(route_fn):
    bars = []
    for b in range(S.NB):
        bars.append([S.read(at(route_fn(b, (j + 1) / S.BEATS))[0]) for j in range(S.BEATS)])
    return S.glyph(bars)


LEV, OMEGA, LEDGER = readings(lambda b, x: ROUTE[b] + (ROUTE[b + 1] - ROUTE[b]) * ease(x))
U_END = ROUTE[-1]
LEV2, OMEGA2, LEDGER2 = readings(lambda b, x: U_END * ((b + x) / S.NB))     # the straight line, same two ends

# ---------------------------------------------------------------- the picture
PG = S.Page(f"object first: {S.SOURCE_NAME}", "the director's route", seed=1101)
LCX, LCY, LS = 178, 258, 108
TCX, TCY, TS = 535, 262, 56
THUMB = {}
for c in CORN:
    cs = S.slice_contours(FIELDS[c][0], FIELDS[c][1], min_len=10)
    THUMB[c] = [(P[::3] if len(P) > 12 else P, col) for P, col in cs]


def tess_proj(V, t):
    """4D points -> page: two planes turning (x-w and y-z), then perspective along w and z"""
    a1, a2 = .21 * t, .13 * t
    X = V.copy().astype(float)
    x, w = X[:, 0] * math.cos(a1) - X[:, 3] * math.sin(a1), X[:, 0] * math.sin(a1) + X[:, 3] * math.cos(a1)
    y, z = X[:, 1] * math.cos(a2) - X[:, 2] * math.sin(a2), X[:, 1] * math.sin(a2) + X[:, 2] * math.cos(a2)
    f4 = 5.0 / (5.0 + w)
    x, y, z = x * f4, y * f4, z * f4
    yaw = .35
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    f3 = 6.0 / (6.0 + z)
    return np.stack([TCX + x * f3 * TS, TCY + y * f3 * TS * .82], 1), f3 * f4


def tesseract_items(t, u, b, reveal_route=True):
    items = []
    V = (np.array(CORN, float) * 2 - 1)
    Pp, sc = tess_proj(V, t)
    for i, ci in enumerate(CORN):
        for a in range(K):
            if ci[a] == 0:
                cj = list(ci); cj[a] = 1
                j = CORN.index(tuple(cj))
                items.append(S.S_(f"te{i}.{a}", [Pp[i], Pp[j]], tuple(int(v * .55) for v in S.AXCOL[a]), 1.0, .15))
    for i, ci in enumerate(CORN):
        s = 13 * sc[i]
        for k, (P, col) in enumerate(THUMB[ci]):
            Q = S.sheet_to_page(P, Pp[i][0], Pp[i][1], s)
            items.append(S.S_(f"th{i}.{k}", Q, tuple(int(v * .8) for v in col), .9, .1))
    if reveal_route:
        steps = ROUTE[:b + 1].tolist() + [u.tolist()]
        Rp, _ = tess_proj(np.array(steps) * 2 - 1, t)
        for k in range(len(Rp) - 1):
            a = int(np.argmax(np.abs(np.array(steps[k + 1]) - np.array(steps[k])))) if k < len(Rp) - 1 else 0
            items.append(S.S_(f"rt{k}", [Rp[k], Rp[k + 1]], S.AXCOL[a], 2.0 if k >= len(Rp) - 4 else 1.2, .1))
        x, y = Rp[-1]
        items.append(S.S_("here", S.dd.ell(x, y, 6, 6, n=16), S.INK, 2.0, .1))
    return items


def slice_items(u, frac=1.0):
    f, col = at(u)
    items = [S.S_("frame", [(LCX - 1.4 * LS, LCY - 1.4 * LS), (LCX + 1.4 * LS, LCY - 1.4 * LS), (LCX + 1.4 * LS, LCY + 1.4 * LS),
                            (LCX - 1.4 * LS, LCY + 1.4 * LS), (LCX - 1.4 * LS, LCY - 1.4 * LS)], S.GHOST, 1.0, .2)]
    for k, (P, c) in enumerate(S.slice_contours(f, col)):
        items.append(S.S_(f"sl{k}", S.sheet_to_page(P, LCX, LCY, LS), c, 1.6, .25))
    return items, f


def circle_items(c):
    if not c:
        return []
    r0, c0, r1, c1 = c["box"]
    p0 = S.sheet_to_page(S.to_sheet(np.array([[c0, r0], [c1, r1]], float)), LCX, LCY, LS)
    cx, cy = p0.mean(0)
    rx, ry = abs(p0[1, 0] - p0[0, 0]) / 2 + 8, abs(p0[1, 1] - p0[0, 1]) / 2 + 8
    return [S.S_("circle", S.dd.ell(cx, cy, rx, ry, -20, 330, n=40), S.YELLOW, 1.6, .5)]


def legend():
    items = []
    for a, name in enumerate(AX):
        x, y = 380 + a * 84, 112
        items.append(S.S_(f"lg{a}", [(x, y), (x + 18, y)], S.AXCOL[a], 2.4, .1))
    return items


def frame(k):
    t_all = k / S.FPS
    t = t_all - S.INTRO
    if t_all >= S.INTRO + S.R.PIECE:
        return PG.render([], None, card=S.credits("object first", "sixteen versions, one object, the director's route",
                                                    ["versions, loft, slices, route, readers: Claude"]))
    if t < 0:
        u = np.zeros(K); b = 0; x = 0.0
        items, f = slice_items(u)
        img = PG.render([("tes", tesseract_items(t_all, u, 0, False), min(1, t_all / 3.0)), ("sl", items, 1.0), ("lg", legend(), 1.0)],
                        "Sixteen versions of the source on a tesseract: one object, six dimensions.")
        draw_legend_text(img)
        return img
    u, b, x = u_at(t)
    ch = CHOICES[b]
    items, f = slice_items(u)
    c = ch["circle"]
    groups = [("tes", tesseract_items(t_all, u, b), 1.0), ("sl", items, 1.0), ("lg", legend(), 1.0),
              ("led", S.ledger_strip(LEDGER, b + 1), 1.0)]
    if c and x < .55:
        groups.append(("circ", circle_items({**c, "box": tuple(c["box"])}), min(1, x / .25)))
    ev = LEDGER[b]
    lt = "a closure" if c and c.get("closure") else "a thing"
    short = {"fit": "fit", "new mark": "new mark", "gap": "gap"}[ev["kind"]]
    cap = (f"Bar {b}: circles L{c['letter']}{' (new)' if c['new'] else ''}, means to {ch['intent']}: "
           f"{'+' if ch['dir'] > 0 else '-'}{ch['axis']}. {short}.") if c else f"Bar {b}: nothing to circle. {short}."
    img = PG.render(groups, cap)
    r = S.read(f)
    L = ev["levels"]
    S.bench(img, [f"u = ({', '.join(f'{v:.2f}' for v in u)})  (isolate, consume, ring, turn)",
                  f"this slice: corners {r['corners']} walls {r['walls']} closures {r['closures']} hidden {r['fear']:.2f}",
                  f"bar {b}: anger {L['anger']:.1f}/{ev['anger_threshold']:.1f} love {L['love']:.2f}/{ev['love_threshold']:.2f} fear {L['fear']:.2f}/{ev['fear_threshold']:.2f}",
                  f"obs {tuple(ev['obs'])}  {ev['kind']}: {ev['engine']}",
                  f"circles {ch['circle']['among'] if c else 0}, ties {ch['ties']}, ink in circle {ch['ink_before']:.0f} -> {ch['ink_after']:.0f}"])
    draw_legend_text(img)
    return img


def draw_legend_text(img):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for a, name in enumerate(AX):
        d.text((380 + a * 84 + 22, 106), name, fill=S.AXCOL[a], font=S.FONT)
    d.text((400, 396), "the object: 16 versions on a 4-cube", fill=S.DIM, font=S.FONT)
    d.text((40, 92), "the slice at the director's point", fill=S.DIM, font=S.FONT)


def main():
    t0 = time.time()
    os.makedirs("out", exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        for s_ in map(float, sys.argv[2:]):
            frame(int(s_ * S.FPS)).save(f"out/of_pv_{s_:.0f}.png")
        return
    mix = S.sound(LEDGER, f"out/object_first_{S.SOURCE_NAME}.wav")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "720x480", "-r", str(S.FPS), "-i", "-",
           "-i", f"out/object_first_{S.SOURCE_NAME}.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
           "-metadata", "comment=HIGH-LEVEL, OUT-OF-SYSTEM WORK", f"out/object_first_{S.SOURCE_NAME}.mp4"]
    with sp.Popen(cmd, stdin=sp.PIPE) as enc:
        for k in range(S.NFR):
            enc.stdin.write(frame(k).convert("RGB").tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("encode failed")
    report()
    print("done", round(time.time() - t0, 1))


def report():
    cnt = lambda Ld: {k: sum(1 for e in Ld if e["kind"] == k) for k in ("fit", "new mark", "gap")}
    rep = {"title": "object first", "marking": "HIGH-LEVEL, OUT-OF-SYSTEM WORK", "seed": SEED, "source": S.SOURCE_NAME, "source_description": S.SOURCE_DESCRIPTION,
           "first_circle": {k: (list(v) if isinstance(v, tuple) else v) for k, v in FIRST.items()},
           "versions": {"".join(map(str, c)): {"strokes": len(VERS[c]), "ink_cells": int((FIELDS[c][0] <= 0).sum()),
                                               "reading": S.read(FIELDS[c][0])} for c in CORN},
           "route": ROUTE.tolist(), "choices": CHOICES,
           "corners_visited": sorted({"".join(str(int(v)) for v in p) for p in ROUTE if np.all((p == 0) | (p == 1))}),
           "interior_bars": int(sum(1 for p in ROUTE[1:] if np.any((p > 0) & (p < 1)))),
           "ledger": LEDGER, "counts": cnt(LEDGER),
           "engines": [{"name": e.name, "triple": e.triple, "born_bar": e.born_bar} for e in OMEGA],
           "straight_line": {"from": [0] * K, "to": U_END.tolist(), "counts": cnt(LEDGER2),
                             "bars_with_a_different_verdict": int(sum(a["kind"] != b["kind"] for a, b in zip(LEDGER, LEDGER2))),
                             "bars_with_a_different_engine": int(sum(a["engine"] != b["engine"] for a, b in zip(LEDGER, LEDGER2)))},
           "letters": len(CIRC2.letters)}
    json.dump(rep, open(f"out/object_first_{S.SOURCE_NAME}_report.json", "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    return rep


if __name__ == "__main__":
    main()
