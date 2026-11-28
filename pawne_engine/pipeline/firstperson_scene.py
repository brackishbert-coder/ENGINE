# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""What a character would see travelling through the five-dimensional space: the cross-section it is standing in.

Exact. Every point of every figure has five coordinates. The screen takes two of them (across and down, around the viewer). The viewer stands at a place in the
other three (depth, colour, vividness), and what is there is only what the figures reach in those three: a point is solid where it is within the viewer's slice, and it
fades as its depth, colour or vividness is away from the viewer's. So a figure that is folded through those axes shows only the part of it that crosses the viewer's
slice, and as the viewer moves along a link its slice moves, and pieces appear, swell, break into arcs, change hue and vanish. Colour and vividness are the offsets from the
viewer's own place, so the world looks different from each place in the space. The page's links are drawn as ribbons through the space and are bright where they cross the slice.
Three gauges at the foot show the viewer's depth, colour and vividness and the path it has just travelled in them.
Analogy, said on the screen: the screen is turned so the viewer's recent motion across the page is up; how wide the slice is (its thickness) is a choice."""
from __future__ import annotations
import math
import numpy as np
from .cutout_scene import _tint, CANVAS, YELLOW

SIGMA = 0.7                                                       # slice thickness, the same on every axis past the screen's two
# Where the viewer stands on the screen. The title and its line take the top of the picture and the gauges
# the foot, so the middle of what is left is a little above the middle of the picture, not below it.
TOP, FOOT = 66.0, 80.0
# Colour comes off axis 3 and vividness off axis 4, so a world with fewer axes than that simply has
# no colour or vividness to show: it is not an error, it is a flatter world.


def first_person_scene(tk, art, rec, verts, viewer, names, seed, fps, seconds, sigma=SIGMA):
    viewer_char = viewer; parts = art["parts"]; chars = art["characters"]; Fill = getattr(tk, "Fill", None); Label = getattr(tk, "Label", None)
    d = tk.Director(f"What {names.get(viewer, viewer)} sees travelling", "exact: the cross-section at its place on every axis past the screen's two; analogy: screen turned to its heading, slice thickness chosen", seed=seed)
    n = min(len(rec), len(verts), int(seconds * fps))
    D = max(r["pos5"].shape[1] for r in rec[:n]) if n else 5                     # the world may have grown during the run: pad earlier frames with zeros
    pad = lambda A: np.hstack([A, np.zeros(A.shape[:-1] + (D - A.shape[-1],))]) if A.shape[-1] < D else A
    POS = [pad(np.asarray(r["pos5"], float)) for r in rec[:n]]; P5 = np.array([P[viewer] for P in POS])
    lo = np.min([P[:, 2:].min(axis=0) for P in POS], axis=0) - 0.1; hi = np.max([P[:, 2:].max(axis=0) for P in POS], axis=0) + 0.1
    k_ = CANVAS[1] * 0.47 * 1.5; cx0, cy0 = CANVAS[0] * 0.5, (TOP + CANVAS[1] - FOOT) / 2
    ang = None; sm = np.zeros(2)
    for f in range(n):
        R = rec[f]; v5 = P5[f]; vh = v5[2:]; Pf = POS[f]; Df = int(R.get("dims", np.asarray(R["pos5"]).shape[1]))
        if f > 0:
            sm = 0.9 * sm + 0.1 * (P5[f, :2] - P5[f - 1, :2]) * fps
        sp = float(np.linalg.norm(sm))
        if ang is None:
            ang = math.atan2(sm[1], sm[0]) if sp > 1e-4 else -math.pi / 2
        elif sp > 0.01:
            tgt = math.atan2(sm[1], sm[0]); dd = (tgt - ang + math.pi) % (2 * math.pi) - math.pi; ang += 0.08 * dd
        hx, hy = math.cos(ang), math.sin(ang)

        def S(X, Y):
            dx = np.asarray(X) - v5[0]; dy = np.asarray(Y) - v5[1]
            return cx0 + (-dx * hy + dy * hx) * k_, cy0 - (dx * hx + dy * hy) * k_
        items = []; seen = 0; nparts = 0
        for (i, q), (c, V) in verts[f].items():
            if c == viewer_char:
                continue                                                   # you do not see yourself
            p = parts[i]; nparts += 1; V = pad(np.asarray(V, float))
            dh = (V[:, 2:] - vh) / sigma; w = np.exp(-(dh ** 2).sum(axis=1)); on = w > 0.2      # the slice: every axis past the screen's two
            if not on.any():
                continue
            seen += 1; X, Y = S(V[:, 0], V[:, 1]); shift = 0.5 * float(np.mean(V[on, 3] - vh[1])) if V.shape[1] > 3 else 0.0; ink = bool(p["ink"]); acc = chars[c]["main"]
            sat_ = max(0.25, 1.0 - 0.7 * abs(float(np.mean(V[on, 4] - vh[2])))) if V.shape[1] > 4 else 1.0
            base = _tint(tuple(p["colour"]), shift, ink, acc); base = tuple(int(v_ * (0.4 + 0.6 * sat_)) for v_ in base)
            if p.get("draw_kind") == "fill" and Fill is not None and float(w.mean()) > 0.3 and len(X) >= 3:
                col = tuple(int(v_ * float(w.mean())) for v_ in base)
                items.append((0.0, Fill(f"p{i}_{q}", list(zip(X.tolist(), Y.tolist())), col, cost=2)))
            m = len(w); run = []
            for j in list(range(m)) + [0]:
                if on[j]:
                    run.append(j)
                if (not on[j] or j == m - 1) and len(run) >= 2:
                    wr = float(np.mean(w[run])); col = tuple(min(255, int(v_ * (0.35 + 0.9 * wr) + 20 * wr)) for v_ in base)
                    items.append((1.0, tk.Stroke(f"s{i}_{q}_{run[0]}", [(float(X[a]), float(Y[a])) for a in run], col, 1.6 + 1.8 * wr, seed + i, step=4.0)))
                    run = []
                elif not on[j]:
                    run = []
        for k, (a, b) in enumerate(R["links"]):                          # the page's relationships, bright where they cross the slice
            tt = np.linspace(0, 1, 16)[:, None]; arch = np.zeros((16, D)); arch[:, 1] = -np.sin(math.pi * tt[:, 0]) * 0.25; arch[:, 2] = np.sin(math.pi * tt[:, 0]) * 0.3; arch[:, 3] = np.sin(2 * math.pi * tt[:, 0]) * 0.3
            Rm = np.eye(D); Rm[:R["R"].shape[0], :R["R"].shape[1]] = R["R"]          # the main view's ribbons: the page's positions, turned by R
            Q = (Pf[a][None, :] * (1 - tt) + Pf[b][None, :] * tt) + arch @ Rm.T
            w = np.exp(-(((Q[:, 2:] - vh) / sigma) ** 2).sum(axis=1)); X, Y = S(Q[:, 0], Q[:, 1]); mine = viewer in (a, b)
            col0 = YELLOW if mine else (120, 130, 140)
            items.append((0.5, tk.Stroke(f"gh{k}", list(zip(X.tolist(), Y.tolist())), tuple(int(v_ * 0.25) for v_ in col0), 1.0, seed + k, step=14.0)))
            run = []
            for j in range(16):
                if w[j] > 0.25:
                    run.append(j)
                if (w[j] <= 0.25 or j == 15) and len(run) >= 2:
                    wr = float(np.mean(w[run])); items.append((0.6, tk.Stroke(f"rb{k}_{run[0]}", [(float(X[a_]), float(Y[a_])) for a_ in run], tuple(int(v_ * (0.4 + 0.6 * wr)) for v_ in col0), 2.8 if mine else 1.8, seed + k, step=6.0)))
                    run = []
                elif w[j] <= 0.25:
                    run = []
        # the viewer, at the foot of the screen, and one gauge per axis past the screen's two (as many as the world has now)
        items.append((2.0, tk.Stroke("me", [(cx0 - 9, cy0 + 8), (cx0, cy0 - 12), (cx0 + 9, cy0 + 8), (cx0 - 9, cy0 + 8)], YELLOW, 2.4, seed, step=4.0)))
        na = max(1, Df - 2); rowh = min(19.0, 76.0 / na); x0, x1 = 40.0, 260.0
        for ax in range(Df - 2):
            y = CANVAS[1] - 80 + ax * rowh
            items.append((3.0, tk.Stroke(f"g{ax}", [(x0, y), (x1, y)], (70, 90, 100), 1.0, seed, step=20.0)))
            for tail in range(0, 40, 8 if na > 6 else 4):
                ff = max(0, f - tail); pxx = x0 + (P5[ff, 2 + ax] - lo[ax]) / max(1e-9, hi[ax] - lo[ax]) * (x1 - x0); hh = max(1.5, min(3.0, rowh / 3))
                items.append((3.0, tk.Stroke(f"gt{ax}_{tail}", [(pxx - 1.5, y - hh), (pxx + 1.5, y - hh), (pxx + 1.5, y + hh), (pxx - 1.5, y + hh), (pxx - 1.5, y - hh)], tuple(int(v_ * (1 - tail / 44.0)) for v_ in YELLOW), 1.2, seed, step=4.0)))
            if Label is not None and (na <= 6 or ax in (0, na - 1)):
                nm_ = ("depth", "colour", "vividness")[ax] if ax < 3 else f"axis {ax + 3}"
                items.append((3.0, Label(f"gl{ax}", (x1 + 8, y - 6), nm_, (150, 170, 180), "hand", 3, "la")))
        items.sort(key=lambda it: it[0]); g = f"f{f}"
        d.group(g, [it for _, it in items], layer="ink"); d.state["reveal"][g] = d.total(g)
        d.caption(f"{f / fps:3.0f}s  {Df} dimensions  depth {vh[0]:+.2f} colour {vh[1]:+.2f} vivid {vh[2]:+.2f}  in slice {seen}/{nparts}")
        d.push(int(round(1000.0 / fps))); d.state["reveal"][g] = 0
    return d


def first_person_frames(tk, art, rec, verts, viewer_of, title_name, seed, fps, n, sigma=SIGMA, t0=0.0, resolved=None):
    """What a worker sees travelling, as one continuous stream (nothing cut): yields the director after each frame.
    rec and verts are filled one frame at a time by the art panel (the hook); each frame is read when it is there and then let go.
    viewer_of(f) is the character the worker stands on at frame f, so the view follows the worker across the art.
    Causal: the gauges are scaled to the range of every axis seen so far (the whole-scene form scales to the whole stretch).

    `resolved(frame)` is how many axes past the screen's two this worker can tell apart yet (queues/earned.py).
    The world keeps every axis either way: the ones a worker has not earned are still there, it simply cannot
    separate them, so two things differing only along one of them fall together for it until it earns that axis.
    Left out, it resolves every axis the world has, as before."""
    parts = art["parts"]; chars = art["characters"]; Fill = getattr(tk, "Fill", None); Label = getattr(tk, "Label", None)
    d = tk.Director(f"What {title_name} sees travelling", "exact: the cross-section at its place on every axis past the screen's two; analogy: screen turned to its heading, slice thickness chosen", seed=seed)
    k_ = CANVAS[1] * 0.47 * 1.5; cx0, cy0 = CANVAS[0] * 0.5, (TOP + CANVAS[1] - FOOT) / 2
    ang = None; sm = np.zeros(2); P5 = []; lo = None; hi = None; D = 5
    for f in range(n):
        while f >= len(rec):
            yield None                                                     # the art panel has not drawn this frame yet
        R = rec[f]; D = max(D, np.asarray(R["pos5"]).shape[1])
        pad = lambda A, D=D: np.hstack([A, np.zeros(A.shape[:-1] + (D - A.shape[-1],))]) if A.shape[-1] < D else A
        padv = pad
        Pf = pad(np.asarray(R["pos5"], float)); viewer = viewer_of(f); viewer_char = viewer
        P5.append(Pf[viewer]); P5 = [pad(x[None, :])[0] for x in P5[-48:]] if len(P5) > 48 else [pad(x[None, :])[0] for x in P5]
        f_hist = len(P5) - 1
        cur = Pf[:, 2:]
        lo = cur.min(axis=0) - 0.1 if lo is None else np.minimum(np.pad(lo, (0, cur.shape[1] - len(lo)), constant_values=np.inf), cur.min(axis=0) - 0.1)
        hi = cur.max(axis=0) + 0.1 if hi is None else np.maximum(np.pad(hi, (0, cur.shape[1] - len(hi)), constant_values=-np.inf), cur.max(axis=0) + 0.1)
        v5 = P5[-1]; Df = int(R.get("dims", np.asarray(R["pos5"]).shape[1]))
        f, f_real = f_hist, f
        naxes = (Pf.shape[1] - 2) if resolved is None else int(resolved(f_real))
        naxes = max(0, min(naxes, Pf.shape[1] - 2))                        # what this worker can tell apart yet
        vh = v5[2:2 + naxes]
        if f > 0:
            sm = 0.9 * sm + 0.1 * (P5[f][:2] - P5[f - 1][:2]) * fps
        sp = float(np.linalg.norm(sm))
        if ang is None:
            ang = math.atan2(sm[1], sm[0]) if sp > 1e-4 else -math.pi / 2
        elif sp > 0.01:
            tgt = math.atan2(sm[1], sm[0]); dd = (tgt - ang + math.pi) % (2 * math.pi) - math.pi; ang += 0.08 * dd
        hx, hy = math.cos(ang), math.sin(ang)

        def S(X, Y):
            dx = np.asarray(X) - v5[0]; dy = np.asarray(Y) - v5[1]
            return cx0 + (-dx * hy + dy * hx) * k_, cy0 - (dx * hx + dy * hy) * k_
        items = []; seen = 0; nparts = 0
        for (i, q), (c, V) in verts[f_real].items():
            if c == viewer_char:
                continue                                                   # you do not see yourself
            p = parts[i]; nparts += 1; V = pad(np.asarray(V, float))
            dh = (V[:, 2:2 + naxes] - vh) / sigma; w = np.exp(-(dh ** 2).sum(axis=1)); on = w > 0.2   # the slice, over the earned axes only
            if not on.any():
                continue
            seen += 1; X, Y = S(V[:, 0], V[:, 1]); shift = 0.5 * float(np.mean(V[on, 3] - vh[1])) if naxes >= 2 else 0.0; ink = bool(p["ink"]); acc = chars[c]["main"]
            sat_ = max(0.25, 1.0 - 0.7 * abs(float(np.mean(V[on, 4] - vh[2])))) if naxes >= 3 else 1.0
            base = _tint(tuple(p["colour"]), shift, ink, acc); base = tuple(int(v_ * (0.4 + 0.6 * sat_)) for v_ in base)
            if p.get("draw_kind") == "fill" and Fill is not None and float(w.mean()) > 0.3 and len(X) >= 3:
                col = tuple(int(v_ * float(w.mean())) for v_ in base)
                items.append((0.0, Fill(f"p{i}_{q}", list(zip(X.tolist(), Y.tolist())), col, cost=2)))
            m = len(w); run = []
            for j in list(range(m)) + [0]:
                if on[j]:
                    run.append(j)
                if (not on[j] or j == m - 1) and len(run) >= 2:
                    wr = float(np.mean(w[run])); col = tuple(min(255, int(v_ * (0.35 + 0.9 * wr) + 20 * wr)) for v_ in base)
                    items.append((1.0, tk.Stroke(f"s{i}_{q}_{run[0]}", [(float(X[a]), float(Y[a])) for a in run], col, 1.6 + 1.8 * wr, seed + i, step=4.0)))
                    run = []
                elif not on[j]:
                    run = []
        for k, (a, b) in enumerate(R["links"]):                          # the page's relationships, bright where they cross the slice
            tt = np.linspace(0, 1, 16)[:, None]; arch = np.zeros((16, D)); arch[:, 1] = -np.sin(math.pi * tt[:, 0]) * 0.25; arch[:, 2] = np.sin(math.pi * tt[:, 0]) * 0.3; arch[:, 3] = np.sin(2 * math.pi * tt[:, 0]) * 0.3
            Rm = np.eye(D); Rm[:R["R"].shape[0], :R["R"].shape[1]] = R["R"]          # the main view's ribbons: the page's positions, turned by R
            Q = (Pf[a][None, :] * (1 - tt) + Pf[b][None, :] * tt) + arch @ Rm.T
            w = np.exp(-(((Q[:, 2:2 + naxes] - vh) / sigma) ** 2).sum(axis=1)); X, Y = S(Q[:, 0], Q[:, 1]); mine = viewer in (a, b)
            col0 = YELLOW if mine else (120, 130, 140)
            items.append((0.5, tk.Stroke(f"gh{k}", list(zip(X.tolist(), Y.tolist())), tuple(int(v_ * 0.25) for v_ in col0), 1.0, seed + k, step=14.0)))
            run = []
            for j in range(16):
                if w[j] > 0.25:
                    run.append(j)
                if (w[j] <= 0.25 or j == 15) and len(run) >= 2:
                    wr = float(np.mean(w[run])); items.append((0.6, tk.Stroke(f"rb{k}_{run[0]}", [(float(X[a_]), float(Y[a_])) for a_ in run], tuple(int(v_ * (0.4 + 0.6 * wr)) for v_ in col0), 2.8 if mine else 1.8, seed + k, step=6.0)))
                    run = []
                elif w[j] <= 0.25:
                    run = []
        # the viewer, at the foot of the screen, and one gauge per axis past the screen's two (as many as the world has now)
        items.append((2.0, tk.Stroke("me", [(cx0 - 9, cy0 + 8), (cx0, cy0 - 12), (cx0 + 9, cy0 + 8), (cx0 - 9, cy0 + 8)], YELLOW, 2.4, seed, step=4.0)))
        # the gauges sit between the picture and the caption, however many there are
        na = max(1, naxes); gy0, gh = CANVAS[1] - FOOT - 10, 52.0
        rowh = min(19.0, gh / na); x0, x1 = 40.0, 260.0
        for ax in range(naxes):
            y = gy0 + ax * rowh
            items.append((3.0, tk.Stroke(f"g{ax}", [(x0, y), (x1, y)], (70, 90, 100), 1.0, seed, step=20.0)))
            for tail in range(0, 40, 8 if na > 6 else 4):
                ff = max(0, f - tail); pxx = x0 + (padv(P5[ff])[2 + ax] - lo[ax]) / max(1e-9, hi[ax] - lo[ax]) * (x1 - x0); hh = max(1.5, min(3.0, rowh / 3))
                items.append((3.0, tk.Stroke(f"gt{ax}_{tail}", [(pxx - 1.5, y - hh), (pxx + 1.5, y - hh), (pxx + 1.5, y + hh), (pxx - 1.5, y + hh), (pxx - 1.5, y - hh)], tuple(int(v_ * (1 - tail / 44.0)) for v_ in YELLOW), 1.2, seed, step=4.0)))
            if Label is not None and (na <= 6 or ax in (0, na - 1)):
                nm_ = ("depth", "colour", "vividness")[ax] if ax < 3 else f"axis {ax + 3}"
                items.append((3.0, Label(f"gl{ax}", (x1 + 8, y - 6), nm_, (150, 170, 180), "hand", 3, "la")))
        items.sort(key=lambda it: it[0]); g = f"f{f_real}"
        d.group(g, [it for _, it in items], layer="ink"); d.state["reveal"][g] = d.total(g)
        reading = "  ".join("%s %+.2f" % (nm, vh[i]) for i, nm in enumerate(("depth", "colour", "vivid")[:naxes]))
        d.caption(f"{t0 + f_real / fps:4.0f}s  {2 + naxes} dimensions  {reading}  in slice {seen}/{nparts}".replace("   ", "  "))
        d.push(int(round(1000.0 / fps))); d.state["reveal"][g] = 0
        rec[f_real] = None; verts[f_real] = None                                    # used; let it go (one continuous pass)
        yield d
        f = f_real
    return d
