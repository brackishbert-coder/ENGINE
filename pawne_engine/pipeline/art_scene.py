# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The art is the picture. The story underneath moves it.

A page of art is traced to pen strokes and cut into pieces: the figures the engine pulls out of it. Each piece is
given to one of the cast. What the character is doing in the story (its job, where it walks, who it is with) is what
happens to its piece of the art: it moves along the walk, its colour turns, it is drawn in, breathed, shaken, eaten
and regrown, or turned through another dimension. The same state makes sound: one voice per piece, pitched from the
piece's colour, placed from where the piece is, thickened when the dimension rises. Nothing here draws the story
itself; showing it (the places, the captions) is a switch, show_story.
"""
from __future__ import annotations
import colorsys, math, random
import numpy as np

from ..ingest.film import CANVAS, _glow
from ..ingest.trace import trace_picture
from ..ingest.sync import RATE

MAX_STROKES = 170


def read_art(path, seed=1, max_side=380, pieces=5):
    """Trace a picture and cut it into pieces. Returns {'size', 'strokes', 'pieces': [[stroke index]]}."""
    import tempfile, os
    from ..readers.formats import read_image
    from PIL import Image, ImageFilter
    im = read_image(path).convert("RGB"); sc = 700.0 / max(im.size)
    if sc < 1:
        im = im.resize((max(8, round(im.width * sc)), max(8, round(im.height * sc))), Image.LANCZOS)
    a = np.asarray(im, float)
    light = im.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(18))       # the paper's own light, page by page: lamp, shadow, fold
    flat = a / np.maximum(np.asarray(light, float), 1.0)                                      # 1.0 is blank paper wherever it lies
    darker = flat.mean(2) < 0.80
    coloured = (np.abs(flat - flat.mean(2, keepdims=True)).max(2) > 0.16) & (flat.mean(2) < 0.95)
    ink = darker | coloured
    H0, W0 = ink.shape; ink[: int(0.04 * H0)] = False; ink[int(0.96 * H0):] = False; ink[:, : int(0.04 * W0)] = False; ink[:, int(0.96 * W0):] = False
    clean = np.full(a.shape, 255, np.uint8); clean[ink] = np.clip(a[ink], 0, 255).astype(np.uint8)
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False); tmp.close()
    try:
        Image.fromarray(clean).save(tmp.name)
        t = trace_picture(tmp.name, crop=None, max_side=max_side, seed=seed)
    finally:
        os.unlink(tmp.name)
    tw, th_ = t["size"]
    def real(x):
        r, g, b = [v / 255.0 for v in x["colour"]]; hi, lo = max(r, g, b), min(r, g, b)
        sa = 0 if hi == 0 else (hi - lo) / hi
        edge = all(px < 0.07 * tw or px > 0.93 * tw or py < 0.06 * th_ or py > 0.93 * th_ for px, py in x["points"])
        hue = 0.0
        if hi > lo:
            d_ = hi - lo; hue = (((g - b) / d_) % 6 if hi == r else (b - r) / d_ + 2 if hi == g else (r - g) / d_ + 4) * 60.0
        beige = sa < 0.5 and 12 < hue < 60 and 0.35 < hi < 0.9 and x["kind"] == "fill"      # the bed's brown scribble
        return not beige and not edge                              # marker or black ink; not the beige of the bed, not the sheet's own edge
    st = [x for x in t["strokes"] if real(x)]
    if len(st) > MAX_STROKES:                                                   # the lines are the drawing; the fills are the colour in it
        order_ = sorted(range(len(st)), key=lambda i: -len(st[i]["points"]))
        thin = [i for i in order_ if st[i]["kind"] == "line"][: int(0.6 * MAX_STROKES)]
        fat = [i for i in order_ if st[i]["kind"] != "line"][: MAX_STROKES - len(thin)]
        st = [st[i] for i in sorted(thin + fat)]
    t = {**t, "strokes": st}
    w, h = t["size"]; gap = 0.035 * max(w, h)
    box = []
    for s in st:
        xs = [p[0] for p in s["points"]]; ys = [p[1] for p in s["points"]]
        box.append((min(xs) - gap, min(ys) - gap, max(xs) + gap, max(ys) + gap))
    parent = list(range(len(st)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(len(st)):
        for j in range(i + 1, len(st)):
            a, b = box[i], box[j]
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(st)):
        groups.setdefault(find(i), []).append(i)
    parts = list(groups.values())
    def centre(g):
        pts = [p for i in g for p in st[i]["points"]]; return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    while len(parts) > pieces:                                                  # the smallest piece joins the nearest one
        parts.sort(key=len); small = parts.pop(0); c = centre(small)
        near = min(range(len(parts)), key=lambda k: (centre(parts[k])[0] - c[0]) ** 2 + (centre(parts[k])[1] - c[1]) ** 2)
        parts[near] = parts[near] + small
    def mid(i):
        pts = st[i]["points"]; return (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
    while len(parts) < pieces:                                                  # a picture that is all one tangle is cut along its widest spread
        parts.sort(key=len); big = parts.pop()
        if len(big) < 8:
            parts.append(big); break
        ms_ = [mid(i) for i in big]; ax = 0 if np.ptp([m[0] for m in ms_]) >= np.ptp([m[1] for m in ms_]) else 1
        cut_ = float(np.median([m[ax] for m in ms_]))
        parts.append([i for i, m in zip(big, ms_) if m[ax] <= cut_]); parts.append([i for i, m in zip(big, ms_) if m[ax] > cut_])
    parts.sort(key=lambda g: -sum(len(st[i]["points"]) for i in g))             # the biggest figure first
    return {"size": (w, h), "strokes": st, "pieces": parts}


def _hls(c):
    r, g, b = [v / 255.0 for v in c]; return colorsys.rgb_to_hls(r, g, b)


def _turn_hue(c, shift, lift=0.0):
    h, l, s = _hls(c)
    r, g, b = colorsys.hls_to_rgb((h + shift) % 1.0, min(0.9, max(0.15, l + lift)), min(1.0, s * 1.05 + 0.05))
    return (int(r * 255), int(g * 255), int(b * 255))


def _hue_of(c):
    return _hls(c)[0]


# what each job does to a piece of art: (move, scale, rotate, ripple, eaten, turn of colour)
def _job_state(job, u, k, walk, rng_phase, prev):
    """u: 0..1 through the scene. Returns dict of the piece's state. walk: (x, y) where its character is on the map."""
    s = {"dx": 0.0, "dy": 0.0, "sc": 1.0, "rot": 0.0, "rip": 0.0, "eaten": 0.0, "hue": 0.0, "pen": 1.0}
    if job in ("carry", "walk", "build"):
        s["dx"], s["dy"] = 0.95 * walk[0], 0.5 * walk[1]
        if job == "build":
            s["sc"] = 0.85 + 0.35 * u
    elif job == "follow":
        s["dx"], s["dy"] = (prev[0] * 0.9 + 40, prev[1] * 0.9 + 25) if prev else (0.0, 0.0)
        s["rot"] = 0.05 * math.sin(6.3 * u + rng_phase)
    elif job == "observe" or job == "listen":
        s["sc"] = 1.0 + 0.06 * math.sin(6.3 * (u * 1.5 + 0.2 * k) + rng_phase)
    elif job == "inspect":
        s["rot"] = 0.22 * math.sin(6.3 * (u * 2 + 0.1 * k) + rng_phase); s["sc"] = 1.0 + 0.1 * math.sin(12.6 * u + rng_phase)
    elif job == "consume":
        s["eaten"] = 0.75 * (0.5 - 0.5 * math.cos(6.3 * u * 1.5 + rng_phase)); s["hue"] = 0.5 * u
    elif job in ("sing", "ask"):
        s["rip"] = 7.0 + 5.0 * math.sin(6.3 * u * 3 + rng_phase)
        s["sc"] = 1.0 + 0.04 * math.sin(6.3 * u * 4)
    elif job == "draw":
        s["pen"] = min(1.0, 0.25 + 1.5 * u)
    return s


def _map_piece(points, centre, st, flat, N_off):
    cx, cy = centre; c, s_ = math.cos(st["rot"]), math.sin(st["rot"]); out = []
    for x, y in points:
        dx, dy = (x - cx) * st["sc"], (y - cy) * st["sc"]
        dx *= flat                                                                # a turn through another axis: the width goes edge-on, then comes back mirrored
        rx, ry = dx * c - dy * s_, dx * s_ + dy * c
        if st["rip"]:
            ry += st["rip"] * math.sin(0.045 * (x + 1.7 * y) + st.get("phase", 0.0))
        out.append((cx + rx + st["dx"] + N_off[0], cy + ry + st["dy"] + N_off[1]))
    return out


def _walk_points(scene, rng, who, motif_waypoints):
    return motif_waypoints


def art_scene(tk, scene, art, jobs_of, order, look, fps, seed, show_story=False, place_strokes=None, lift=None):
    """One scene of art, moved by the story. Returns (director, voices) where voices[name] = list of (freq, amp, pan, copies)
    per frame, for the sound."""
    ms = int(round((scene["end"] - scene["start"]) * 1000 / 10.0)) * 10
    d = tk.Director(scene["place"] if show_story else "", seed=seed); step = max(10, int(round(1000.0 / fps / 10.0)) * 10)
    rng = random.Random(seed)
    w, h = art["size"]; box = (40, 60, CANVAS[0] - 40, CANVAS[1] - 60)
    s0 = min((box[2] - box[0]) / w, (box[3] - box[1]) / h)
    ox, oy = (box[0] + box[2]) / 2 - w * s0 / 2, (box[1] + box[3]) / 2 - h * s0 / 2
    base = [([(ox + x * s0, oy + y * s0) for x, y in s["points"]], tuple(s["colour"]), s["kind"]) for s in art["strokes"]]
    pieces = art["pieces"]; who = [n for n in scene["who"] if n in order]
    owner = {}                                                                    # piece -> the character who carries it
    for k, g in enumerate(pieces):
        owner[k] = order[k % len(order)]
    cents = []
    for g in pieces:
        pts = [p for i in g for p in base[i][0]]; cents.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    from .story_film import place_geometry
    _, wps = place_geometry(scene["motif"], rng, look["swirl"]); cx0, cy0 = CANVAS[0] / 2, CANVAS[1] / 2
    wps = [(x - cx0, y - cy0) for x, y in wps]
    frames = max(1, ms // step)
    if show_story:
        d.caption(scene["caption"])
    palette = look["colours"] or [tk.CYAN]
    phases = {k: rng.random() * 6.28 for k in range(len(pieces))}
    voices = {n: [] for n in order}
    N = (lift or {}).get("N", 2); copies = 2 ** max(0, min(3, N - 2)) if N > 2 else 1
    for f in range(frames):
        u = f / max(1, frames - 1)
        walkers = {}
        items = []; trail = None
        flat_all = 1.0
        if scene["beat"] == "turn":                                               # the turn: the whole page is turned through another axis
            flat_all = math.cos(math.pi * u)
        for k, g in enumerate(pieces):
            name = owner[k]; active = name in who
            job = jobs_of(name, scene)
            seg = (u * (len(wps) - 1)); a = int(seg) % len(wps); b = (a + 1) % len(wps); e = seg - int(seg); e = e * e * (3 - 2 * e)
            walk = (wps[a][0] + (wps[b][0] - wps[a][0]) * e, wps[a][1] + (wps[b][1] - wps[a][1]) * e)
            walk = (walk[0] * (0.6 + 0.1 * (k % 3)), walk[1] * (0.6 + 0.1 * (k % 3)))
            st = _job_state(job, u, k, walk, phases[k], walkers.get(order[(k - 1) % len(order)]))
            walkers[name] = (st["dx"], st["dy"])
            if not active:
                st = {**st, "dx": 0.0, "dy": 0.0, "rot": 0.0, "sc": 1.0, "rip": 0.0, "eaten": 0.0}
            st["phase"] = phases[k]
            tint = palette[k % len(palette)]; shift_to = (_hue_of(tint) - _hue_of(base[g[0]][1])) * 0.5
            hue = (shift_to * (0.4 + 0.6 * u) if active else 0.0) + st["hue"] + 0.05 * look["warmth"]
            dim = 1.0 if active else 0.62
            drop = st["eaten"]
            ordered = list(g)
            for rank, i in enumerate(ordered):
                if drop and (rank / max(1, len(ordered) - 1)) > 1.0 - drop:       # the tail of the piece is eaten
                    continue
                if st["pen"] < 1.0 and (rank / max(1, len(ordered))) > st["pen"]:
                    continue
                pts, col, kind = base[i]
                colour = _glow(_turn_hue(col, hue, 0.12))
                colour = tuple(int(c * dim) for c in colour)
                for ci in range(copies):
                    off = (0.0, 0.0); fl = flat_all; sc2 = 1.0
                    if copies > 1:                                                # a higher dimension: copies of the page on the corners of a cube, each turned
                        ang = [0.0, 2.1, 4.2]; sx = sy = 0.0
                        for bit in range(3):
                            if (ci >> bit) & 1:
                                sx += math.cos(ang[bit] + 0.6 * u) * 125; sy += math.sin(ang[bit] + 0.6 * u) * 80
                        off = (sx, sy); sc2 = 0.55; fl = flat_all * math.cos(math.pi * (u * 0.5 + 0.17 * ci))
                        if (i + ci) % 2:
                            continue
                    cc = {**st, "dx": st["dx"] * sc2, "dy": st["dy"] * sc2, "sc": st["sc"] * sc2}
                    cen = (CANVAS[0] / 2 + (cents[k][0] - CANVAS[0] / 2) * sc2, CANVAS[1] / 2 + (cents[k][1] - CANVAS[1] / 2) * sc2)
                    base_pts = [(CANVAS[0] / 2 + (x - CANVAS[0] / 2) * sc2, CANVAS[1] / 2 + (y - CANVAS[1] / 2) * sc2) for x, y in pts] if sc2 != 1.0 else pts
                    mapped = _map_piece(base_pts, cen, cc, fl, off)
                    items.append(tk.Stroke(f"a{k}_{i}_{ci}", mapped, colour, 3.4 if kind == "fill" else 3.8, seed + i))
            # the voice: pitched from the piece's colour, placed from where it is, thickened by the copies
            mx = cents[k][0] + st["dx"]
            hh = (_hue_of(_turn_hue(base[g[0]][1], hue)) % 1.0)
            freq = 110.0 * 2 ** (hh * 3.0)
            amp = (0.0 if not active else 0.9) * (1.0 - 0.6 * drop) * (0.35 + 0.65 * (st["pen"] if st["pen"] < 1 else 1.0))
            voices[name].append((freq, amp, max(-1.0, min(1.0, (mx - CANVAS[0] / 2) / (CANVAS[0] / 2))), copies))
        if show_story and place_strokes:
            for pi, pts in enumerate(place_strokes):
                items.append(tk.Stroke(f"pl{pi}", [(x + 0, y) for x, y in pts], (70, 80, 90), 2.0, seed + 900 + pi))
        name = f"f{f}"
        d.group(name, items, layer="ink")
        d.state["reveal"][name] = d.total(name)
        d.push(step)
        d.state["reveal"][name] = 0
    return d, voices


def voices_audio(voices, seconds, fps, sr=RATE, gain=0.5):
    """One voice per character: its piece's colour is the pitch, its place on the page the pan, its amplitude the piece shown.
    More copies (a higher dimension) thicken the voice with more detuned partners."""
    n = int(round(seconds * sr)); out = np.zeros((2, n))
    t_frames = None
    for name, fr in voices.items():
        if not fr:
            continue
        F = np.array([x[0] for x in fr]); A = np.array([x[1] for x in fr]); P = np.array([x[2] for x in fr]); C = np.array([x[3] for x in fr], float)
        tt = np.arange(n) / sr; pos = tt * fps
        idx = np.clip(pos, 0, len(fr) - 1)
        freq = np.interp(idx, np.arange(len(fr)), F); amp = np.interp(idx, np.arange(len(fr)), A)
        pan = np.interp(idx, np.arange(len(fr)), P); cop = np.interp(idx, np.arange(len(fr)), C)
        ph = np.cumsum(2 * np.pi * freq / sr)
        sig = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.18 * np.sin(3 * ph)
        for j, det in enumerate((1.004, 0.996, 1.011)):                              # each doubling of the copies brings in another partner
            on = np.clip(np.log2(cop) - j, 0.0, 1.0)
            sig += on * 0.5 * np.sin(ph * det + j)
        env = amp * (0.5 - 0.5 * np.cos(np.clip(tt / 0.4, 0, 1) * np.pi)) * (0.5 - 0.5 * np.cos(np.clip((tt[-1] - tt) / 0.4, 0, 1) * np.pi))
        sig = sig * env * 0.08 * gain
        l = np.sqrt(0.5 * (1 - pan)); r = np.sqrt(0.5 * (1 + pan))
        out[0] += sig * l; out[1] += sig * r
    return out
