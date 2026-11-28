# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The characters read from the art, turned through four dimensions by the structure pages, drawn by the Doodle Director.

One scene is one art page and one structure page. The art page has been read into characters (cut out as filled shapes and
lines, kept in their own colours) and their relationships. The structure page is laid on them as links. Then the exact
machinery in characters.dynamics runs, and every frame is what it did: where each character is in four dimensions, what
colour each of its parts has turned to, how well the clocks agree. The same numbers make the sound.

The world the characters live in is drawn too: nested sheets that turn with them, the page's links as ribbons through five
dimensions with travellers on them, rings that cut across the biggest character, and an echo of it in another cross-section.
What the 96969 wave engine's glyph ledger decides runs the scene: a bar that fits changes nothing, a bar that cannot be
read holds the travellers and the springs, and a new route adds a link (and the loops are counted again).

On the screen: the computation, stated exactly (title and the readout line). A second line says, in words marked as
analogy, what the picture is standing in for. The story (the places, the walking) is not drawn unless asked for.
"""
from __future__ import annotations
import colorsys, math
import numpy as np

from ..ingest.film import CANVAS
from ..characters.dynamics import Page, PLANE_NAMES, PLANES_AT
from ..characters.figure import figure_part
from .math_scene import doodle_graph
from ..wave.config import load as wave_load
from ..wave.sim import simulate as wave_simulate, fingerprint as wave_fingerprint
from ..wave.rule import raw_levels, run_glyph

BEAT_N = {"arrival": 2, "journey": 3, "problem": 3, "turn": 4, "party": 5, "world": 5}
BEAT_K = {"arrival": 0.5, "journey": 0.9, "problem": 1.6, "turn": 0.3, "party": 2.6, "world": 1.2}
ORANGE, YELLOW, TEAL, PINK = (247, 128, 63), (255, 206, 71), (65, 187, 168), (240, 97, 130)


def _tint(col, shift, ink, accent):
    r, g, b = [v / 255.0 for v in (accent if ink else col)]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    s = min(1.0, s * 1.5 + 0.12); l = min(0.78, max(0.46, l * 1.15 + (0.12 if ink else 0.0)))
    r, g, b = colorsys.hls_to_rgb((h + shift) % 1.0, l, s)
    return (int(r * 255), int(g * 255), int(b * 255))


CHALK = (226, 224, 212)                                          # dark ink drawn on the black screen: pale, like chalk on a board


def _true_colour(turned, own, ink, k):
    """Drawing only: k of the way (0..1) from the turned colour to the colour the part was drawn in (dark ink as chalk)."""
    if k <= 0:
        return turned
    own = CHALK if ink else tuple(int(v) for v in own)
    return tuple(int(round((1 - k) * a + k * b)) for a, b in zip(turned, own))


def _dim(c, k):
    return tuple(int(v * k) for v in c)


def _driver(seconds, seed):
    """The 96969 wave engine run for this scene's length, and its glyph ledger bar by bar. None if the scene is too short for two bars."""
    try:
        cfg = wave_load(None, {"seconds": float(seconds), "points": 61, "frame_ms": 100, "projection_seed": 1 + seed % 997, "scene_seed": seed})
        sim = wave_simulate(cfg); levels = raw_levels(sim, cfg, cfg.bar)
        if len(levels) < 2:
            return None
        _, ledger = run_glyph(levels)
        return {"bar": cfg.bar, "ledger": ledger, "fingerprint": wave_fingerprint(sim)}
    except Exception:
        return None


def cutout_frames(tk, scene, art, structure, look, fps, seed, N=None, show_links=False, interpret=True, scaffold=True, hook=None, likeness=0.0, colour_likeness=0.0, skip=0):
    """The art panel as a stream: yields the director after each frame is pushed (one continuous world; nothing is cut). cutout_scene runs it to the end.

    `skip` is how many frames to live through without drawing. The world is not a recording and cannot be
    wound forward: to show it as it is a quarter of an hour in, it has to have been there. Those frames are
    stepped exactly as they would be, and only the drawing and the recording are left out, so what is drawn
    afterwards is the world the long way round rather than a fresh one wearing a late clock."""
    """Returns (director, voices, run) where voices[name] = [(freq, amp, pan, copies) per frame]."""
    N = int(N or BEAT_N.get(scene["beat"], 3)); K0 = BEAT_K.get(scene["beat"], 1.0)          # no cap: any number of dimensions
    ms = int(round((scene["end"] - scene["start"]) * 1000 / 10.0)) * 10; step = max(10, int(round(1000.0 / fps / 10.0)) * 10)
    graph = [doodle_graph(x) for x in structure] if isinstance(structure, list) else doodle_graph(structure)   # D64: a list of structure pages is all read
    pg = Page(art, graph, seed, N); frames = max(1, ms // step); dt = step / 1000.0
    pg.likeness = float(likeness)                                # drawing only: how closely the screen keeps the page's own layout
    if art.get("canvas") == "one":
        pg.turned_squeeze = 1.0 / 1.7                            # drawing only: the turned world was spread 1.7x for one wide picture; one canvas holds them all
    if hook:
        hook.setup(pg)
    drv = None if hook else _driver(ms / 1000.0, seed)
    d = tk.Director(*(hook.title(N, pg) if hook else (f"exact: {N}D, {pg.n} parts, {len(pg.links)} links", "analogy: hue drifts with the clock; colour, vividness = axes 4, 5")), seed=seed)
    chars = art["characters"]; parts = art["parts"]; W, H = art["size"]
    box = (CANVAS[0] * 0.5, CANVAS[1] * 0.52); unit = CANVAS[1] * 0.47
    Fill = getattr(tk, "Fill", None)
    cache = []                                                   # each part's points, relative to its character's centre, in page units
    looks = hook is not None and getattr(hook, "machines_look", False)           # D60: the machines' reading of each piece decides how it is drawn
    alt = []                                                     # with looks: each part's other shape (invented if cache holds the drawn one)
    for p in parts:
        c = chars[int(pg.char_of_i[p["id"]])]; cx, cy = c["centroid"]
        if looks:
            kind, pts, _ = figure_part(p, seed)
            alt.append(([np.column_stack([(pts[:, 0] - cx) / pg.scale, (pts[:, 1] - cy) / pg.scale])], kind))
        if interpret and not looks:                                            # a new shape from the part's measurements; the picture's own outline is not used
            kind, pts, _ = figure_part(p, seed)
            p["draw_kind"] = kind
            cache.append([np.column_stack([(pts[:, 0] - cx) / pg.scale, (pts[:, 1] - cy) / pg.scale])])
        elif p["kind"] == "fill":
            p["draw_kind"] = "fill"
            cache.append([np.array([[(x - cx) / pg.scale, (y - cy) / pg.scale] for x, y in p["polygon"]])])
        else:
            p["draw_kind"] = "line"
            cache.append([np.array([[(x - cx) / pg.scale, (y - cy) / pg.scale] for x, y in q]) for q in p["paths"]])
    accent = [c["main"] for c in chars]
    primary = max(range(pg.nc), key=lambda i: chars[i]["area"])
    ledger = []; voices = {f"c{i}": [] for i in range(pg.nc)}; routes = []; new_links = set(); last_bar = -1; outcomes = {"fit": 0, "gap": 0, "new mark": 0}
    order_ids = sorted(range(pg.n), key=lambda i: -parts[i]["area"])
    S = lambda X, Y: (box[0] + np.asarray(X) * unit, box[1] + np.asarray(Y) * unit)
    def circle(cx, cy, r, n=10):
        return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    kind_now = "fit"
    for f in range(frames):
        t = f * dt; u = f / max(1, frames - 1); g = min(1.0, u / 0.3); g = g * g * (3 - 2 * g)      # each scene opens on the art as it was drawn; the page's links grow in over its first third
        K = K0; pg.mod["anger"] = 1.0; pg.mod["fear"] = 1.0
        if drv:                                                                       # the completed bar's reading directs the next bar
            b = int(t / drv["bar"])
            e = drv["ledger"][min(len(drv["ledger"]) - 1, b - 1)] if b >= 1 else None
            if e:
                kind_now = e["kind"]; obs = e["obs"]
                pg.mod["anger"] = 1.0 + 0.5 * obs[0]; K = K0 * (1.0 + 0.4 * obs[1]); pg.mod["fear"] = 1.0 + 0.4 * obs[2]
                if kind_now == "gap":
                    g *= 0.15                                                         # nothing can be read: hold
                if b != last_bar:
                    last_bar = b; outcomes[kind_now] += 1
                    if kind_now == "new mark":                                        # a new route is registered: a link no page drew
                        for off in range(pg.nc):
                            a_ = (len(routes) * 2 + 1 + off) % pg.nc; b_ = (a_ + 3) % pg.nc
                            if pg.add_link(a_, b_):
                                new_links.add((a_, b_)); routes.append({"t": round(t, 3), "bar": b, "link": [a_, b_], "loops": pg.after["b1"], "pieces": pg.after["b0"]}); break
        if f < skip:                                      # living through it, not drawing it
            if hook:
                pg.pulls = {}                                 # what hook.pre does, without keeping the frame
            pg.step(dt, K, gain=g)
            continue
        if hook:
            hook.pre(t, pg)
        r = pg.step(dt, K, gain=g)
        drift = pg.drift()
        items = []
        # the world: a band sweeping through, nested sheets, the page's links as ribbons with travellers, rings across the biggest character
        if scaffold and N >= 3 and not hook:
            sweep = box[0] - 330 + 660 * ((t / 17.0) % 1)
            if Fill is not None:
                items.append((60.0, Fill("mb", [(sweep, 60), (sweep + 34, 50), (sweep - 16, CANVAS[1] - 40), (sweep - 50, CANVAS[1] - 30)], (52, 30, 14), cost=2)))
        if scaffold:
            for L_ in range(3):
                z = (L_ - 1) * 0.5
                cor = [[-2.3, -1.05, z, -0.3 * L_, 0.2 * L_], [2.3, -1.05, z, 0.25 * L_, -0.2 * L_], [2.3, 1.05, z, -0.25 * L_, 0.2 * L_], [-2.3, 1.05, z, 0.3 * L_, -0.2 * L_]]
                X, Y, _, _ = pg.proj_pts(cor); sx, sy = S(X, Y)
                items.append((50.0, tk.Stroke(f"sh{L_}", list(zip(sx.tolist(), sy.tolist())) + [(float(sx[0]), float(sy[0]))], _dim((ORANGE, YELLOW, TEAL)[L_], 0.38), 1.5, seed + L_, step=14.0)))
            for j, (a_, b_) in enumerate(pg.links):
                uu = np.linspace(0, 1, 12)[:, None]; arch = np.stack([np.sin(math.pi * uu[:, 0]) * 0.12 * math.sin(t * 0.19 + a_), -np.sin(math.pi * uu[:, 0]) * 0.22,
                                                                     np.sin(math.pi * uu[:, 0]) * 0.3 * math.sin(a_ + b_ + t * 0.11), np.sin(2 * math.pi * uu[:, 0]) * 0.3,
                                                                     np.sin(math.pi * uu[:, 0]) * 0.25 * math.cos(a_ - b_)], axis=1)
                arch = np.hstack([arch, np.zeros((len(arch), pg.D - 5))]) if pg.D > 5 else arch
                P5 = pg.pos[a_][None, :] * (1 - uu) + pg.pos[b_][None, :] * uu + arch
                X, Y, Z, Fc = pg.screen_line(a_, b_, P5); sx, sy = S(X, Y); fresh = (a_, b_) in new_links
                cc = YELLOW if (a_ + b_) % 2 else ORANGE
                items.append((45.0, tk.Stroke(f"rb{j}", list(zip(sx.tolist(), sy.tolist())), _dim(cc, 0.95 if fresh else 0.42), 2.2 if fresh else 1.4, seed + j, step=9.0)))
                for k in range(1 if j % 2 == 0 else 0):
                    prog = (t * (0.065 + 0.009 * (j % 4)) + k * 0.43 + j * 0.137) % 1
                    if kind_now == "gap":
                        prog = math.floor(prog * 6) / 6
                    ix = min(len(sx) - 1, int(prog * (len(sx) - 1)))
                    items.append((44.0, tk.Stroke(f"tv{j}_{k}", circle(float(sx[ix]), float(sy[ix]), 3.2, 5), (TEAL, YELLOW, PINK)[(j + k) % 3], 2.6, seed)))
            if N >= 3 and not hook:
                for ring in range(3):
                    ang = np.linspace(0, 2 * math.pi, 21)
                    cage = np.stack([0.55 * np.cos(ang), 0.36 * np.sin(ang), 0.25 * np.sin(ang * (ring + 1) + t * 0.4), 0.3 * np.cos(ang + 0.3 * t), 0.25 * np.sin(ang - 0.24 * t)], axis=1)
                    cage = np.hstack([cage, np.zeros((len(cage), pg.D - 5))]) if pg.D > 5 else cage
                    off = np.zeros(pg.D); off[1] = -0.3
                    X, Y, _, _ = pg.proj_pts(cage + pg.pos[primary] + off); sx, sy = S(X, Y)
                    items.append((40.0 - ring, tk.Stroke(f"pr{ring}", list(zip(sx.tolist(), sy.tolist())), _dim((ORANGE, YELLOW, TEAL)[ring], 0.5), 1.3, seed + ring, step=9.0)))
        if looks:
            seen = hook.look(t)
            pg.likeness = np.array([seen["char_L"][c] for c in range(pg.nc)]); pg.pull = seen["pull"]
        for i in order_ids:
            p = parts[i]; c = int(pg.char_of_i[i]); shift = math.sin(drift[i]) * 0.26
            dk = p["draw_kind"]; shapes = cache[i]
            if looks:
                reading, ck, bright = seen["part"][i]
                col = _true_colour(_tint(p["colour"], shift, p["ink"], accent[c]), p["colour"], p["ink"], ck)
                col = tuple(int(v * bright) for v in col)
                if reading == "inside":                          # read as its inside: the interpreter's own shape for it
                    shapes, dk = alt[i]
            else:
                col = _true_colour(_tint(p["colour"], shift, p["ink"], accent[c]), p["colour"], p["ink"], colour_likeness)
            for q, pts in enumerate(shapes):
                if len(pts) < 2:
                    continue
                if hook is not None and getattr(hook, "wants_vertices", False):
                    hook.vertex(i, q, c, pg.vertices5(c, pts))
                X, Y, Z, F = pg.screen(c, pts)
                sx = box[0] + X * unit; sy = box[1] + Y * unit; fac = float(np.mean(F))
                shade = tuple(int(min(255, v * (0.55 + 0.45 * min(1.4, fac) / 1.4))) for v in col)
                path = list(zip(sx.tolist(), sy.tolist())); dz = float(np.mean(Z))
                if dk == "fill" and Fill is not None and len(path) >= 3:
                    items.append((dz, Fill(f"p{i}", path, shade, cost=3)))
                    edge = tuple(min(255, int(v * 1.25 + 25)) for v in shade)
                    items.append((dz - 0.001, tk.Stroke(f"o{i}_{q}", path + [path[0]], edge, 1.8, seed + i)))
                else:
                    if dk == "fill":
                        path = path + [path[0]]
                    items.append((dz, tk.Stroke(f"p{i}_{q}", path, shade, 2.4 if p["ink"] else 3.2, seed + i)))
                if N >= 3 and not hook and i == pg._big[primary] and pg.Rhist and p["draw_kind"] == "fill":      # the echo: the same character in the cross-section a moment ago, in the next colour axis over
                    Xe, Ye, Ze, _ = pg.project(c, pts, R=pg.Rhist[0], shift=(-0.2, 0.05, 0.0, 0.25, 0.0)); ex, ey = S(Xe, Ye)
                    items.append((float(np.mean(Ze)) + 0.5, tk.Stroke(f"e{i}_{q}", list(zip(ex.tolist(), ey.tolist())) + [(float(ex[0]), float(ey[0]))], _dim(col, 0.32), 1.1, seed + i, step=9.0)))
        if hook:
            more, cap_h = hook.post(t, pg, S, tk, seed); items += more
        items.sort(key=lambda tv: -tv[0])
        if show_links:
            for a_, b_ in pg.links:
                pa = pg.project(a_, np.zeros((1, 2))); pb = pg.project(b_, np.zeros((1, 2)))
                items.append((90.0, tk.Stroke(f"lk{a_}_{b_}", [(box[0] + pa[0][0] * unit, box[1] + pa[1][0] * unit), (box[0] + pb[0][0] * unit, box[1] + pb[1][0] * unit)], (90, 100, 120), 1.4, seed)))
        name = f"f{f}"
        d.group(name, [it for _, it in items], layer="ink")
        d.state["reveal"][name] = d.total(name)
        word = {"fit": "fit", "gap": "WAIT", "new mark": "NEW ROUTE"}[kind_now]
        d.caption(cap_h if hook else f"t {t:4.1f} {word} r {r:.2f} loops {pg.before['b1']}>{pg.after['b1']} pieces {pg.before['b0']}>{pg.after['b0']}")
        d.push(step)
        d.state["reveal"][name] = 0
        # the sound: one voice per character; its parts' clocks are the pitch, where it is on the screen the pan, depth the loudness
        for c in range(pg.nc):
            members = np.nonzero(pg.char_of_i == c)[0]
            ph = float(np.angle(np.exp(1j * pg.theta[members]).mean())) if len(members) else 0.0
            X, Y, Z, F = pg.project(c, np.zeros((1, 2)))
            hh = (ph / (2 * math.pi)) % 1.0
            freq = 110.0 * 2 ** (hh * 3.0)
            amp = max(0.0, min(1.0, 0.25 + 0.75 * float(F[0]))) * (0.5 + 0.5 * r) * (0.3 if kind_now == "gap" else 1.0)
            if hook:
                fm, am = hook.voice(t, c); freq *= fm; amp = min(1.0, amp * am)
            voices[f"c{c}"].append((freq, amp, max(-1.0, min(1.0, float(X[0]) * unit / (CANVAS[0] * 0.5))), 1 + (N - 2) * int(abs(pg.pos[c][3]) > 0.35)))
        if f % max(1, int(round(fps / 2))) == 0:
            ledger.append({"t": round(t, 3), "agreement": round(r, 5), "reading": kind_now, "speeds": {PLANE_NAMES[p]: round(float(pg.speeds[p]), 4) for p in PLANES_AT[pg.N]},
                           "orthogonality_error": pg.orthogonality_error()})
        yield d
    run = {"N": N, "parts": pg.n, "characters": [{"id": c["id"], "name": c["name"], "parts": len(c["parts"]), "colours": c["colours"][:3]} for c in chars],
           "page_nodes_laid": {str(k): v for k, v in pg.sigma.items()}, "links": [list(l) for l in pg.links],
           "art_touches": [list(e) for e in pg.art_edges], "topology_before": pg.before, "topology_after": pg.after,
           "driver": ({"bar_seconds": drv["bar"], "bars": len(drv["ledger"]), "outcomes": outcomes, "fingerprint": drv["fingerprint"], "new_routes": routes} if drv else None),
           "hook": (hook.summary(pg) if hook else None), "ledger": ledger, "max_orthogonality_error": max([x["orthogonality_error"] for x in ledger] + [0.0])}
    return d, voices, run


def _drain(gen):
    """run a frame stream to its end and return what it returns (the whole-scene form, as before)"""
    try:
        while True:
            next(gen)
    except StopIteration as e:
        return e.value


def cutout_scene(*args, **kwargs):
    """the whole scene at once: (director, voices, run)"""
    return _drain(cutout_frames(*args, **kwargs))
