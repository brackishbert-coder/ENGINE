# HIGH-LEVEL, OUT-OF-SYSTEM WORK
from __future__ import annotations
import json, math, random
from pathlib import Path
import numpy as np

from ..cast import load_cast, save_cast, draw_body, read_body, learn
from ..doodle_reader import read_doodle, interpret_to_structure
from ..doodle_reader.reader import COLOURS
from ..director.chain import ChainDirector
from ..director.toolkit import get_toolkit
from ..director.credits import append_credits
from ..ingest.film import Clock, CANVAS, _circle
from ..ingest.sync import RATE, to_48k
from ..mapping import MapWorld, Mover, Source, hear
from ..music import Score, render as render_score, scale_pitches
from ..remix import analyse, make_plan, render_plan
from ..story import make_script, script_events
from ..theme import read_theme, apply_theme

BOX = (70, 90, 650, 420)
PX_PER_METRE = 20.0


def _wave(points, swirl, rng, steps=8):
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln; amp = swirl * 0.25 * ln * (1 if rng.random() < 0.5 else -1)
        for i in range(1, steps + 1):
            u = i / steps
            out.append((a[0] + dx * u + nx * amp * math.sin(math.pi * u), a[1] + dy * u + ny * amp * math.sin(math.pi * u)))
    return out


def place_geometry(motif, rng, swirl):
    """Strokes (lists of points) that draw the place, and the waypoints characters walk between."""
    x0, y0, x1, y1 = BOX; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; w, h = x1 - x0, y1 - y0
    if motif == "scatter":
        wp = [(x0 + rng.random() * w, y0 + rng.random() * h) for _ in range(6)]
        return [_circle(x, y, 14, rng, 10) for x, y in wp], wp
    if motif == "chain":
        wp = [(x0 + w * i / 6, cy + 70 * math.sin(i * 1.1)) for i in range(7)]
        return [_wave(wp, swirl, rng)] + [_circle(x, y, 9, rng, 8) for x, y in wp], wp
    if motif == "branch":
        fork = (x0 + w * 0.4, cy); arms = [(x1, y0 + 20), (x1, cy), (x1, y1 - 20)]
        wp = [(x0, cy), fork] + arms
        return [_wave([(x0, cy), fork], swirl, rng)] + [_wave([fork, a], swirl, rng) for a in arms] + [_circle(a[0], a[1], 10, rng, 8) for a in arms], wp
    if motif == "hub":
        outer = [(cx + 0.38 * w * math.cos(a), cy + 0.38 * h * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
        return [_circle(cx, cy, 36, rng, 16)] + [[(cx, cy), o] for o in outer] + [_circle(o[0], o[1], 14, rng, 10) for o in outer], [(cx, cy)] + outer
    if motif == "cycle":
        ring = [(cx + 0.4 * w * math.cos(a), cy + 0.38 * h * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)]
        return [_wave(ring, swirl * 0.3, rng)], ring[:-1]
    loops = []
    for k in range(3):
        a0 = k * math.pi / 3
        loops.append([(cx + 0.38 * w * math.cos(t) * math.cos(a0) - 0.2 * h * math.sin(t) * math.sin(a0),
                       cy + 0.38 * w * math.cos(t) * math.sin(a0) * 0.6 + 0.3 * h * math.sin(t) * math.cos(a0)) for t in np.linspace(0, 2 * math.pi, 22)])
    wp = [l[i] for i in (0, 5, 11, 16) for l in loops]
    return loops, wp


def _grade(rgb, look):
    f = 0.45 + 0.55 * look["brightness"]; wm = look["warmth"] * 60
    return (int(max(0, min(255, rgb[0] * f + wm))), int(max(0, min(255, rgb[1] * f))), int(max(0, min(255, rgb[2] * f - wm))))


def body_strokes(tk, rig, look, seed, origin=(0.0, 0.0), scale=58.0):
    """The rigged body as pen strokes around `origin`."""
    rng = random.Random(seed); ox, oy = origin
    def col(n):
        c = COLOURS.get(n, COLOURS["black"])
        if 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] < 90:                          # dark ink would vanish on the black screen
            c = (225, 228, 232)
        return _grade(c, {**look, "brightness": max(look["brightness"], 0.6)})
    asp = max(0.6, min(1.8, rig["torso"].get("aspect", 1.0)))
    items = [tk.Stroke("torso", [(x, oy + (y - oy) * asp) for x, y in _circle(ox, oy, scale / 2, rng, 14)], col(rig["torso"]["colour"]), 3, seed)]
    for i, p in enumerate(rig["parts"]):
        x, y, r = p["dx"] * scale, p["dy"] * scale, max(3.0, p["size"] * scale / 2)
        items.append(tk.Stroke(f"p{i}", _circle(ox + x, oy + y, r, rng, 10), col(p["colour"]), 3, seed + i + 1))
        d = math.hypot(x, y)
        if d > r + scale / 2:
            k0, k1 = (scale / 2) / d, (d - r) / d
            items.append(tk.Stroke(f"l{i}", [(ox + x * k0, oy + y * k0), (ox + x * k1, oy + y * k1)], col(p["colour"]), 2, seed + i + 50))
    return items


def _structure(item, reader="doodle", annotators=()):
    """A structure from a dict, a .json file or a picture. The picture goes through the named reader, then each named annotator (see pawne_engine.modules)."""
    from ..modules import read_structure
    return read_structure(item, reader, annotators)


def _scene(tk, scene, rigs, look, fps, seed, credits, rng):
    """One scene as a director. Returns (director, trajectories {name: [(t_ms, x, y)]})."""
    ms = int(round((scene["end"] - scene["start"]) * 1000 / 10.0)) * 10
    d = tk.Director(scene["place"], seed=seed); clk = Clock(d, fps)
    if scene["beat"] == "credits":
        append_credits(d, credits, ms)
        if not d.specs:
            d.hold(ms, caption=None)
        return d, {}
    d.caption(scene["caption"])
    colours = [_grade(c, look) for c in look["colours"]] or [tk.CYAN]
    strokes, wps = place_geometry(scene["motif"], rng, look["swirl"])
    items = [tk.Stroke(f"s{i}", pts, colours[i % len(colours)], 3, seed + i) for i, pts in enumerate(strokes)]
    d.group("place", items, layer="ink"); d.draw("place", frames=10, ms=clk.step, caption=scene["caption"]); clk.t += 10 * clk.step
    who = [n for n in scene["who"] if n in rigs]
    start = {}
    for k, n in enumerate(who):
        start[n] = wps[(k * 2) % len(wps)]
        d.group(f"c:{n}", body_strokes(tk, rigs[n], look, seed + 7 * k, start[n]), layer="sticky")
        d.draw(f"c:{n}", frames=5, ms=clk.step, head=False); clk.t += 5 * clk.step
    cut = max(300, int(look["cut_seconds"] * 1000)); glide = max(clk.step * 2, int(cut * 0.6))
    drift = (math.cos(math.radians(look["drift"])), math.sin(math.radians(look["drift"])))
    traj = {n: [(clk.t, *start[n])] for n in who}; cur = {n: start[n] for n in who}; idx = {n: (k * 2) % len(wps) for k, n in enumerate(who)}
    t_end = ms
    while clk.t + glide < t_end:
        nxt = {}
        for n in who:
            idx[n] = (idx[n] + 1 + int(rng.random() * 2)) % len(wps); nxt[n] = wps[idx[n]]
        frames = max(1, glide // clk.step)
        a = dict(cur)
        for f in range(frames):
            u = (f + 1) / frames; u = u * u * (3 - 2 * u)
            for n in who:
                d.state["offset"][f"c:{n}"] = (a[n][0] - start[n][0] + (nxt[n][0] - a[n][0]) * u, a[n][1] - start[n][1] + (nxt[n][1] - a[n][1]) * u)
            tt = (clk.t - 0) / 1000.0
            d.state["offset"]["place"] = (drift[0] * 6 * math.sin(tt * 0.5), drift[1] * 6 * math.sin(tt * 0.5))
            clk.push()
        for n in who:
            traj[n].append((clk.t, *nxt[n])); cur[n] = nxt[n]
        clk.until(clk.t + (cut - glide))
    clk.until(t_end)
    return d, traj


def _footsteps(scene, traj, order, sr=RATE):
    """The characters' arrivals as notes on the map, heard from the middle of the place. Returns stereo (2, n)."""
    n = int(round((scene["end"] - scene["start"]) * sr))
    if not traj or n <= 0:
        return np.zeros((2, max(n, 0)))
    w = MapWorld(); sources = []
    pool = scale_pitches(57, "minor", 57, 57 + 36)
    for k, (name, pts) in enumerate(traj.items()):
        sc = Score(tempo=60.0); tr = sc.track(name, "pluck", 0.7)
        for j, (t_ms, x, y) in enumerate(pts[1:]):
            tr.add(max(0.0, (t_ms - pts[0][0]) / 1000.0 - 0.05), 0.5, pool[(order.index(name) * 5 + j * 2) % len(pool)], 0.8)
        audio = render_score(sc)
        audio = np.pad(audio, ((0, 0), (0, max(0, n - audio.shape[1]))))[:, :n]
        ts = np.array([p[0] for p in pts], float) / 1000.0; xs = np.array([p[1] for p in pts]) / PX_PER_METRE; ys = np.array([p[2] for p in pts]) / PX_PER_METRE
        t0 = ts[0]
        path = lambda t, ts=ts, xs=xs, ys=ys, t0=t0: np.stack([np.interp(t + t0, ts, xs), np.interp(t + t0, ts, ys)])
        w.add_mover(Mover(name, [], path=path)); w.add_source(Source(name, audio, mover=name, gain=8.0))
        sources.append(name)
    cx, cy = (BOX[0] + BOX[2]) / 2 / PX_PER_METRE, (BOX[1] + BOX[3]) / 2 / PX_PER_METRE
    listener = lambda t: np.stack([np.full(np.size(t), cx), np.full(np.size(t), cy)])
    out, _ = hear(w, listener, seconds=n / sr)
    return out


def make_story_film(song, out, structures=(), themes=(), cast_dir=None, mode="whole", seed=0, seconds=None, fps=12, width=720, height=480,
                    credits=(), toolkit="doodle", workers=0, log=print, learn_after=True, style=None, intensity=0.5, world=None, reader="doodle", annotators=(), art=True, show_story=False, motion="cutouts", show_links=False, interpret=True, scaffold=True):
    from ..mp4.aac_encoder import AAC_SAMPLE_RATE
    from ..mp4.director_bridge import render_director_mp4
    from ..readers.formats import read_audio
    if song is None:                                                  # no recording given: the engine writes its own song from the pages
        from .compose_song import compose_song
        pcm, made = compose_song([_structure(x, reader, annotators) for x in structures], seconds or 90.0, seed)
        log("composed a song from the pages: " + "; ".join(f"page {m['page']} at {m['start']}s, {m['tempo']} per minute" for m in made))
    else:
        s, r = read_audio(str(song)); pcm = to_48k(s, r)
        if pcm.shape[0] != 2:
            pcm = pcm.T
    if seconds:
        pcm = pcm[:, : int(seconds * RATE)]
    if mode in ("remix", "both") or style:
        from ..remix.render import arrange
        an = analyse(pcm); pcm, _ = arrange(pcm, an, mode if mode != "whole" else "remix", seed, intensity, style)
    an = analyse(pcm)
    total = pcm.shape[1] / RATE
    section_starts = [an["bars"][a][0] / RATE for a, _ in [tuple(x["bars"]) for x in an["sections"]]] if an["sections"] and an["bars"] else None
    cast = load_cast(cast_dir) if cast_dir else load_cast("/nonexistent")
    structs = [_structure(x, reader, annotators) for x in structures]
    script = make_script(structs, cast, total, sections=section_starts, credits=list(credits), seed=seed)
    th = [read_theme(p) for p in themes] or [{"palette": [(120, 200, 220), (235, 210, 30)], "background": (0, 0, 0),
                                                  "dials": {"brightness": 0.7, "warmth": 0.0, "busyness": 0.3, "turbulence": 0.3, "lean_degrees": 0.0, "symmetry": 0.0}}]
    wld = None
    if world:                                                          # the deeper room: an N-dimensional Life world that really runs, shown before the party
        from .world_scene import make_world, world_caption
        wld = make_world(int(world), seed)
        i = next(k for k, x in enumerate(script["scenes"]) if x["beat"] == "party"); pt = script["scenes"][i]
        mid = pt["start"] + 0.2 * (pt["end"] - pt["start"])                # the party keeps most of its time: its set-up alone takes about three seconds
        pv = script["scenes"][i - 1]
        need = min(10.0, 0.14 * script["seconds"])                       # a fair share of the film, taken from the party and the scene before it
        begin = max(pv["start"] + 0.5 * (pv["end"] - pv["start"]), min(pt["start"], mid - need))
        pv["end"] = begin
        room = {"beat": "world", "motif": "tangle", "weight": 0.0, "start": begin, "end": mid, "place": "the deeper room", "who": [], "credits": [],
                "caption": world_caption(wld),
                "world": {k: wld[k] for k in ("N", "rule", "pops", "seed_used", "agrees")}}
        pt["start"] = mid; script["scenes"].insert(i, room)
    script = apply_theme(script, th)
    motif = script.get("dominant") or "scatter"
    tk = get_toolkit(toolkit)
    rigs_raw = {}
    for name, rep in cast.items():
        rb = read_body(draw_body(name, rep.jobs, rep.films, motif, seed, slot=sorted(cast).index(name)), name)
        if rb["rig"]:
            rigs_raw[name] = rb["rig"]
    log(f"story: {script['source']} ({script['dominant']}); {len(script['scenes'])} scenes; bodies read: {len(rigs_raw)}/{len(cast)}")
    chain = ChainDirector("Story film"); rng = random.Random(seed); mix = pcm.copy(); order = list(cast)
    trajs = []
    arts = []; math_ledger = []; cut_runs = []
    if art and themes and motion == "cutouts":                        # the art read as characters, parts and relationships; the structure pages turn them through four dimensions
        from ..characters.extract import read_page
        from .cutout_scene import cutout_scene
        from .art_scene import voices_audio
        arts = [read_page(p, seed + i) for i, p in enumerate(themes)]
        log("art read as characters: " + ", ".join(f"{len(a['characters'])} characters, {len(a['parts'])} parts, {len(a['relations'])} relations" for a in arts))
    elif art and themes:                                                # the art pages are the picture: traced and cut into the figures the cast will carry
        from .art_scene import read_art, art_scene, voices_audio
        arts = [read_art(p, seed + i) for i, p in enumerate(themes)]
        log("art: " + ", ".join(f"{len(a['strokes'])} strokes in {len(a['pieces'])} figures" for a in arts))
        jobs_of = lambda name, scene: (cast[name].jobs or ["observe"])[int(scene["start"]) % max(1, len(cast[name].jobs or [0]))]
    for k, sc in enumerate(script["scenes"]):
        look = sc.get("look") or script["scenes"][0]["look"]
        if arts and motion == "cutouts" and sc["beat"] != "credits":
            from .cutout_scene import BEAT_N
            Nk = BEAT_N.get(sc["beat"], 3)
            if sc["beat"] == "world" and sc.get("world"):
                Nk = int(sc["world"]["N"])          # no cap
            d, voices, run_ = cutout_scene(tk, sc, arts[k % len(arts)], structs[k % len(structs)], look, fps, seed + k, Nk, show_links, interpret, scaffold)
            cut_runs.append({"scene": k, "beat": sc["beat"], "art_page": k % len(arts), "structure_page": k % len(structs), **run_})
            traj = {}; st = voices_audio(voices, sc["end"] - sc["start"], fps)
        elif arts and sc["beat"] != "credits":
            ps = place_geometry(sc["motif"], random.Random(seed + k), look["swirl"])[0] if show_story else None
            if motion == "math":
                from .math_scene import math_scene
                from .world_scene import world_audio
                Nk = {"arrival": 2, "journey": 2, "problem": 3, "turn": 3, "party": 4}.get(sc["beat"], 3)
                if sc["beat"] == "world" and sc.get("world"):
                    Nk = min(4, int(sc["world"]["N"]))
                d, runr = math_scene(tk, sc, arts[k % len(arts)], structs[k % len(structs)], jobs_of, order, look, fps, seed + k, Nk, show_story)
                math_ledger.extend({"scene": k, "beat": sc["beat"], "N": Nk, **x} for x in runr["ledger"])
                traj = {}; st = world_audio({"boards": runr["touched"]}, sc["end"] - sc["start"])
                sc = {**sc, "world": None}
            else:
                d, voices = art_scene(tk, sc, arts[k % len(arts)], jobs_of, order, look, fps, seed + k, show_story, ps, sc.get("world"))
                traj = {}; st = voices_audio(voices, sc["end"] - sc["start"], fps)
            if motion != "math" and sc["beat"] == "world":
                from .world_scene import world_audio
                wa = world_audio(wld, sc["end"] - sc["start"]) * 1.2; m = min(st.shape[1], wa.shape[1]); st = st.copy(); st[:, :m] += wa[:, :m]
        elif sc["beat"] == "world":
            from .world_scene import world_scene, world_audio
            d = world_scene(tk, sc, look, fps, wld, _circle, Clock, _grade); traj = {}
            st = world_audio(wld, sc["end"] - sc["start"]) * 1.2
        else:
            d, traj = _scene(tk, sc, rigs_raw, look, fps, seed + k, credits, rng)
            st = _footsteps(sc, traj, order)
        chain.add(d); trajs.append(traj)
        a = int(round(sc["start"] * RATE)); b = min(mix.shape[1], a + st.shape[1])
        if b > a:
            mix[:, a:b] += 0.35 * st[:, : b - a]
    peak = float(np.abs(mix).max())
    if peak > 0.92:
        mix *= 0.92 / peak
    chain_ms = sum(ms for _, ms in chain.specs); count = max(1, round(chain_ms * fps / 1000)); want = count * AAC_SAMPLE_RATE // fps
    mix = mix[:, :want] if mix.shape[1] >= want else np.pad(mix, ((0, 0), (0, want - mix.shape[1])))
    log(f"film {chain_ms / 1000:.1f} s, {count} frames")
    render_director_mp4(chain, out, fps=fps, width=width, height=height, pcm=mix, channels=2, workers=workers)
    if learn_after and cast_dir:
        events = script_events(script, cast)
        save_cast({n: learn(r, events[n], seed) for n, r in cast.items()}, cast_dir)
    if cut_runs:
        import json as _json
        with open(str(out) + ".ledger.json", "w") as fh:
            _json.dump({"what": "for every scene: the art page read as characters, the structure page laid on them as links, the graph invariants before and after, "
                                "and the clocks' agreement and plane speeds every half second", "scenes": cut_runs}, fh)
    if math_ledger:
        import json as _json
        with open(str(out) + ".ledger.json", "w") as fh:
            _json.dump({"what": "every touch the cast made on the running world: who, which job, which node of the doodle page, which layer and cell, and what changed", "touches": math_ledger}, fh)
    return {"output": str(out), "seconds": round(chain_ms / 1000, 2), "scenes": len(script["scenes"]), "source": script["source"],
            "sections": len(an["sections"]), "script": script}
