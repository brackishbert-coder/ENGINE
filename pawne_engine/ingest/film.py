# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A film from the song, the diagrams and the drawings.

Each diagram becomes a graph drawn on the sheet, and a marker walks it, one step on each beat of the song, while a
voice says where it lands. Each drawing is traced into pen strokes and drawn. Everything is drawn through the
plugged-in toolkit; every scene is its own director, joined by a chain.
"""
from __future__ import annotations
import math
import random

import numpy as np

from ..director.chain import ChainDirector
from ..director.toolkit import get_toolkit
from ..speech import say, voice as named_voice
from .sync import RATE, to_48k

CANVAS = (720, 480)
SPEECH_RATE = 22050


# ---------------------------------------------------------------- layout
def _components(ids, edges):
    parent = {i: i for i in ids}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        if a != b:
            parent[find(a)] = find(b)
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def layout(ids, edges, box=(60, 90, 660, 420)):
    """Each connected group on a circle. Groups sit in rows; in each row a group's share of the width follows its size,
    so a big group is not squeezed beside small ones. Returns ({id: (x, y)}, radius for a node)."""
    comps = sorted(_components(ids, edges), key=lambda c: -len(c))
    W, H = box[2] - box[0], box[3] - box[1]
    cols = max(1, min(math.ceil(math.sqrt(len(comps) * W / H)), len(comps)))
    rows = math.ceil(len(comps) / cols)
    ch = H / rows
    biggest = len(comps[0])
    # rows hold groups of similar size: deal the sorted groups out row by row
    row_of = [comps[r * cols:(r + 1) * cols] for r in range(rows)]
    node_r = max(10, min(24, int(min(W / cols, ch) / (1.5 + 0.5 * biggest))))
    pos = {}
    for r, row in enumerate(row_of):
        share = [max(2, len(c)) for c in row]
        total = float(sum(share))
        x0 = box[0]
        for comp, sh in zip(row, share):
            cw = W * sh / total
            cx, cy = x0 + cw / 2, box[1] + (r + 0.5) * ch
            x0 += cw
            n = len(comp)
            if n == 1:
                pos[comp[0]] = (cx, cy)
                continue
            ry = ch / 2 - node_r - 18
            rx = cw / 2 - node_r - 14
            need = n * node_r * 2.3 / (2 * math.pi)          # the circle must be long enough for its nodes
            ry, rx = max(ry, need * 0.8, node_r * 1.6), max(rx, need, node_r * 1.6)
            for j, i in enumerate(comp):
                a = -math.pi / 2 + 2 * math.pi * j / n
                pos[i] = (cx + rx * math.cos(a), cy + ry * math.sin(a))
    return pos, node_r


def _circle(cx, cy, r, rng, n=14, wobble=0.07):
    pts = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        w = 1 + wobble * math.sin(3 * a + rng.random())
        pts.append((cx + r * w * math.cos(a), cy + r * w * math.sin(a)))
    return pts


def _curve(a, b, bend, n=10):
    (x0, y0), (x1, y1) = a, b
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    cx, cy = mx - dy / L * bend, my + dx / L * bend
    return [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1)
            for t in (k / n for k in range(n + 1))]


def _trim(path, r0, r1):
    """Shorten a path so it starts and ends at the rims of the two node circles."""
    def cut(pts, r):
        x0, y0 = pts[0]
        for k, (x, y) in enumerate(pts):
            if math.hypot(x - x0, y - y0) >= r:
                return pts[k:]
        return pts[-2:]
    p = cut(path, r0)
    p = cut(p[::-1], r1)[::-1]
    return p if len(p) >= 2 else [path[0], path[-1]]


# ---------------------------------------------------------------- clock
class Clock:
    """Keeps one running time for a scene, in the milliseconds the director will record."""
    def __init__(self, d, fps):
        self.d, self.t, self.step = d, 0, max(10, int(round(1000.0 / fps / 10.0)) * 10)

    def push(self, ms=None):
        ms = self.step if ms is None else int(round(ms / 10.0)) * 10
        self.d.push(ms)
        self.t += ms

    def until(self, t_ms):
        while self.t + self.step / 2 < t_ms:
            self.push()


# ---------------------------------------------------------------- scenes
def graph_scene(tk, title, nodes, edges, beats, window_ms, fps, seed, voice_name, speak=True, palette=None):
    """nodes: [{'id','label','say','note'}]; edges: [{'from','to'}]. Returns (director, speech cues [(ms, text, voice)])."""
    ink = {"warm": tk.WARM, "cyan": tk.CYAN, "yellow": tk.YELLOW, "ghost": tk.GHOST}
    rng = random.Random(seed)
    d = tk.Director(title, seed=seed)
    clk = Clock(d, fps)
    ids = [n["id"] for n in nodes]
    pairs = [(e["from"], e["to"]) for e in edges if e["from"] in ids and e["to"] in ids]
    pos, r = layout(ids, pairs)
    by_id = {n["id"]: n for n in nodes}
    d.caption(title)
    node_groups, edge_groups = [], []
    for n in nodes:
        x, y = pos[n["id"]]
        items = [tk.Stroke(f"c_{n['id']}", _circle(x, y, r, rng), tk.INK, 3, seed),
                 tk.Label(f"l_{n['id']}", (x, y - 1), n["label"][:6], tk.YELLOW, kind="label", cost=2, anchor="mm")]
        if n["note"]:
            items.append(tk.Label(f"n_{n['id']}", (x, y + r + 12), n["note"][:22], tk.DIM, kind="small", cost=3, anchor="mm"))
        node_groups.append(d.group(f"node:{n['id']}", items, layer="ink"))
    d.draw(node_groups, frames=8, ms=clk.step, caption=title); clk.t += 8 * clk.step
    seen = {}
    for k, (a, b) in enumerate(pairs):
        if a == b:
            x, y = pos[a]
            path = _circle(x, y - r - 9, 9, rng, n=12, wobble=0.0)
            head = [(x + 6, y - r - 17), (x + 1, y - r - 1), (x - 8, y - r - 8)]
        else:
            both = (b, a) in pairs
            bend = (0.22 if a < b else -0.22) * math.hypot(pos[b][0] - pos[a][0], pos[b][1] - pos[a][1]) if both else 0.0
            path = _trim(_curve(pos[a], pos[b], bend), r + 1, r + 3)
            (xa, ya), (xb, yb) = path[-2], path[-1]
            ang = math.atan2(yb - ya, xb - xa)
            head = [(xb - 9 * math.cos(ang - 0.45), yb - 9 * math.sin(ang - 0.45)), (xb, yb),
                    (xb - 9 * math.cos(ang + 0.45), yb - 9 * math.sin(ang + 0.45))]
        col = tk.CYAN if a != b else tk.GHOST
        edge_groups.append(d.group(f"edge:{k}", [tk.Stroke(f"e{k}", path, col, 2, seed + k), tk.Stroke(f"h{k}", head, col, 2, seed + k)], layer="ink"))
    d.draw(edge_groups, frames=10, ms=clk.step, caption=None); clk.t += 10 * clk.step
    # the marker
    x0, y0 = pos[ids[0]]
    d.group("marker", [tk.Stroke("m", _circle(x0, y0, 6, rng, n=10, wobble=0.0), tk.WARM, 4, seed),
                       tk.Stroke("m2", _circle(x0, y0, 2.5, rng, n=8, wobble=0.0), tk.WARM, 4, seed)], layer="sticky")
    d.draw("marker", frames=2, ms=clk.step, head=False); clk.t += 2 * clk.step
    outs = {}
    for a, b in pairs:
        outs.setdefault(a, []).append(b)
    # hop times: beats at least ~620 ms apart, inside the window
    hops, last = [], clk.t
    for bt in beats:
        if bt >= clk.t + 300 and bt <= window_ms - 400 and bt - last >= 620:
            hops.append(bt); last = bt
    if len(hops) < 2:
        hops = list(range(clk.t + 700, window_ms - 400, 700))
    cur, cues, last_speech_end = ids[0], [], 0
    cur_pos = pos[cur]
    for t_hit in hops:
        choices = [c for c in outs.get(cur, []) if c != cur]
        if not choices:
            choices = [c for c in ids if c != cur] or [cur]
        nxt = rng.choice(choices)
        target = pos[nxt]
        glide = max(80, min(420, t_hit - clk.t))
        frames = max(1, int(round(glide / clk.step)))
        x1, y1 = cur_pos
        for f in range(frames):
            u = (f + 1) / frames
            u = u * u * (3 - 2 * u)
            d.state["offset"]["marker"] = (x1 - x0 + (target[0] - x1) * u, y1 - y0 + (target[1] - y1) * u)
            d.state["caption"] = by_id[nxt]["say"] + (" - " + by_id[nxt]["note"] if by_id[nxt]["note"] else "")
            clk.push()
        cur, cur_pos = nxt, target
        n = by_id[cur]
        if speak and clk.t >= last_speech_end:
            text = n["say"] + ((", " + n["note"]) if n["note"] and rng.random() < 0.7 else "")
            cues.append((clk.t - glide // 2, text, voice_name))
            last_speech_end = clk.t + 350 + 140 * len(text.split()) + 40 * len(text)
        clk.until(t_hit + 120)
    clk.until(window_ms)
    return d, cues


def _glow(colour):
    """Marker colours are made for white paper; on the dark sheet keep the hue but lift the brightness."""
    r, g, b = colour
    top = max(r, g, b)
    if top < 70:
        return (170, 210, 170)
    k = min(3.2, 200.0 / top) if top < 200 else 1.0
    return (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)))


def art_scene(tk, title, traced, window_ms, fps, seed, canvas=CANVAS):
    d = tk.Director(title, seed=seed)
    clk = Clock(d, fps)
    w, h = traced["size"]
    box = (40, 60, canvas[0] - 40, canvas[1] - 60)
    s = min((box[2] - box[0]) / w, (box[3] - box[1]) / h)
    ox, oy = (box[0] + box[2]) / 2 - w * s / 2, (box[1] + box[3]) / 2 - h * s / 2
    items = []
    for k, st in enumerate(traced["strokes"]):
        pts = [(ox + x * s, oy + y * s) for x, y in st["points"]]
        items.append(tk.Stroke(f"s{k}", pts, _glow(tuple(st["colour"])), 3.0 if st["kind"] == "fill" else 3.2, seed + k))
    d.group("art", items, layer="ink")
    d.caption(title)
    draw_frames = max(8, int(0.82 * (window_ms - clk.t) / clk.step))
    d.draw("art", frames=draw_frames, ms=clk.step, eased=False); clk.t += draw_frames * clk.step
    clk.until(window_ms)
    return d, []


def _dream_colour(colour, turn):
    import colorsys
    r, g, b = [v / 255.0 for v in colour]
    h, l, sat = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb((h + turn) % 1.0, min(0.85, l * 1.05 + 0.05), min(1.0, sat * 1.1 + 0.1))
    return (int(r * 255), int(g * 255), int(b * 255))


def _dream_warp(points, centre, k, rng_phase):
    """Swirl and ripple the pen path: the further the generation, the stronger the drift. Pure arithmetic, seeded."""
    cx, cy = centre
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        r = math.hypot(dx, dy)
        a = 0.18 * k * math.exp(-r / 260.0) * 2.2
        ca, sa = math.cos(a), math.sin(a)
        nx, ny = cx + dx * ca - dy * sa, cy + dx * sa + dy * ca
        nx += 9.0 * k * math.sin(0.021 * y + rng_phase)
        ny += 9.0 * k * math.cos(0.017 * x + rng_phase * 1.7)
        out.append((nx, ny))
    return out


def dream_scene(tk, title, traced, window_ms, fps, seed, canvas=CANVAS, generations=3):
    """The picture is drawn as it is, then dreamed: each generation is the same pen strokes swirled, rippled and turned
    to other colours, laid over the sheet. The ink stays; the picture drifts."""
    d = tk.Director(title, seed=seed)
    clk = Clock(d, fps)
    w, h = traced["size"]
    box = (40, 60, canvas[0] - 40, canvas[1] - 60)
    s = min((box[2] - box[0]) / w, (box[3] - box[1]) / h)
    ox, oy = (box[0] + box[2]) / 2 - w * s / 2, (box[1] + box[3]) / 2 - h * s / 2
    centre = (canvas[0] / 2, canvas[1] / 2)
    base = [([(ox + x * s, oy + y * s) for x, y in st["points"]], tuple(st["colour"]), st["kind"]) for st in traced["strokes"]]
    names = []
    parts = [0.34] + [0.66 / generations] * generations
    left = window_ms - clk.t
    for g in range(generations + 1):
        items = []
        for k, (pts, col, kind) in enumerate(base):
            if g and k % 2 == (g % 2):
                continue                      # later generations keep half the strokes, a different half each time
            if g:
                pts = _dream_warp(pts, centre, g, 1.3 * g)
                colour = _dream_colour(col, 0.19 * g)
            else:
                colour = col
            items.append(tk.Stroke(f"g{g}s{k}", pts, _glow(colour), 3.0 if kind == "fill" else 3.2, seed + 37 * g + k))
        name = f"dream{g}"
        d.group(name, items, layer="ink")
        names.append(name)
        d.caption(title if g == 0 else f"{title}, dreamed {g}")
        frames = max(6, int(0.8 * parts[g] * left / clk.step))
        d.draw(name, frames=frames, ms=clk.step, eased=False); clk.t += frames * clk.step
        if g < generations:
            clk.until(window_ms - int(left * sum(parts[g + 1:])))
    clk.until(window_ms)
    return d, []


# ---------------------------------------------------------------- speech mixing
def synthesise(cues, voices):
    """[(ms, text, voice_name)] -> [(start_sample_48k, mono float array)]. Identical phrases are made once."""
    cache, out = {}, []
    for ms, text, vname in cues:
        key = (text, vname)
        if key not in cache:
            x, sr = say(text, named_voice(vname), SPEECH_RATE)
            cache[key] = to_48k(x[:, None].astype(np.float64), sr)[0]
        out.append((int(ms * RATE / 1000), cache[key]))
    return out


def mix_speech(pcm, placed, gain=0.6, duck=0.5):
    """Song (2, n) plus speech. The song is lowered under each phrase. Returns a new (2, n) array."""
    n = pcm.shape[1]
    env, voice_bus = np.ones(n), np.zeros(n)
    ramp = int(0.05 * RATE)
    for start, x in placed:
        if start >= n:
            continue
        end = min(n, start + len(x))
        voice_bus[start:end] += x[: end - start] * gain
        a, b = max(0, start - ramp), min(n, end + ramp)
        env[a:b] = np.minimum(env[a:b], duck)
    k = int(0.06 * RATE)
    env = np.convolve(np.pad(env, (k // 2, k - k // 2 - 1), mode="edge"), np.ones(k) / k, mode="valid")
    out = pcm * env + voice_bus
    peak = float(np.abs(out).max())
    return out / peak * 0.95 if peak > 0.95 else out


# ---------------------------------------------------------------- the whole film
def build_film(manifest, structure, traces, beats, total_ms, toolkit="doodle", fps=12, seed=1, title=None, titles=None,
               voices=("narrator", "tenor", "alto", "baritone", "elder", "bass"), speak=True, intro_ms=5000,
               credits=(), credits_ms=6000, dream=False):
    """Returns (chain director, speech cues [(ms, text, voice)])."""
    from ..director.credits import append_credits
    titles = titles or {}
    tk = get_toolkit(toolkit)
    chain = ChainDirector(title or "Film")
    sources = [f for f in manifest["files"] if f["role"] in ("structure", "art")]
    intro = tk.Director(title or "Film", seed=seed)
    intro.card([title] if title else [], intro_ms)
    chain.add(intro)
    outro = tk.Director(title or "Film", seed=seed)
    append_credits(outro, credits, credits_ms)
    outro_ms = sum(ms for _, ms in outro.specs)
    body = total_ms - intro_ms - outro_ms
    if body < 3000 * len(sources):
        raise ValueError("The audio is too short for this many files.")
    graphs, weights = {}, []
    for f in sources:
        key = f"{f['role']}:{f['slot']}"
        if f["role"] == "structure":
            nn = [n for n in structure["nodes"] if n["source"] == key]
            graphs[key] = (nn, [e for e in structure["edges"] if e["source"] == key])
            weights.append(1.0 + 0.05 * len(nn))
        else:
            weights.append(1.4)
    sw = sum(weights)
    clock, cues, vi = intro_ms, [], 0
    for k, (f, w) in enumerate(zip(sources, weights)):
        key = f"{f['role']}:{f['slot']}"
        length = int(round(body * w / sw / 10.0)) * 10
        if k == len(sources) - 1:
            length = total_ms - outro_ms - clock
        chapter_beats = [b - clock for b in beats if clock <= b < clock + length]
        label = titles.get(key, f["name"])
        if f["role"] == "structure":
            nn, ee = graphs[key]
            vname = voices[vi % len(voices)]; vi += 1
            d, c = graph_scene(tk, label, nn, ee, chapter_beats, length, fps, seed + k, vname, speak)
        else:
            d, c = (dream_scene if dream else art_scene)(tk, label, traces[key], length, fps, seed + k)
        chain.add(d)
        cues += [(clock + ms, text, v) for ms, text, v in c]
        clock += sum(ms for _, ms in d.specs)
    chain.add(outro)
    return chain, cues


def produce_film(req, titles=None, crops=None, workers=0, speak=True, log=print, seconds=None, credits_title=None, dream=False):
    """Files and a seed in, one MP4 out: the song with spoken paths over it, one chapter per file.
    crops: {'art:1': (left, top, right, bottom)} fractions of each picture to trace. seconds: cut the song short (tests)."""
    from ..mp4.aac_encoder import AAC_SAMPLE_RATE
    from ..mp4.director_bridge import render_director_mp4
    from ..readers.formats import read_audio
    from .inputs import inventory
    from .structure import build_structure
    from .trace import trace_picture
    manifest = inventory(req)
    structure = build_structure(manifest)
    audio = next(f for f in manifest["files"] if f["role"] == "audio")
    samples, rate = read_audio(audio["path"])
    pcm = to_48k(samples, rate)
    if seconds:
        pcm = pcm[:, : int(seconds * RATE)]
    from .sync import find_beats
    beats, _ = find_beats(pcm)
    total_ms = round(pcm.shape[1] * 1000 / RATE)
    traces = {}
    for f in manifest["files"]:
        if f["role"] == "art":
            key = f"art:{f['slot']}"
            traces[key] = trace_picture(f["path"], crop=(crops or {}).get(key), seed=req.seed)
            log(f"traced {f['name']}: {len(traces[key]['strokes'])} strokes")
    titles = dict(structure.get("titles", {}), **(titles or {}))
    chain, cues = build_film(manifest, structure, traces, beats, total_ms, req.toolkit, req.fps, req.seed,
                             title=credits_title, titles=titles, speak=speak, credits=req.credits, credits_ms=req.credits_ms, dream=dream)
    chain_ms = sum(ms for _, ms in chain.specs)
    count = max(1, round(chain_ms * req.fps / 1000))
    want = count * AAC_SAMPLE_RATE // req.fps
    log(f"film {chain_ms / 1000:.1f} s, {count} frames, {len(cues)} spoken phrases")
    placed = synthesise(cues, None) if speak else []
    mixed = mix_speech(pcm, placed) if placed else pcm
    if mixed.shape[1] >= want:
        mixed = mixed[:, :want]
    else:
        mixed = np.pad(mixed, ((0, 0), (0, want - mixed.shape[1])))
    render_director_mp4(chain, req.output, fps=req.fps, width=req.width, height=req.height, pcm=mixed,
                        channels=2, motion_tolerance=req.motion_tolerance, workers=workers)
    return {"output": str(req.output), "frames": count, "seconds": round(count / req.fps, 2), "phrases": len(cues),
            "beats": len(beats), "fingerprint": manifest["fingerprint"],
            "strokes": {k: len(v["strokes"]) for k, v in traces.items()}}
