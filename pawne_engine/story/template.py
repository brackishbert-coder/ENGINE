# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The Mad Lib. Skeleton: arrival, one place per page (the journey, with one page marked as the problem and the next as the turn),
a party, credits. Blanks: who is in each scene, the place's name, its caption, the time it gets, the song section it lines up
with. They fill from the story the reader found; a default Pawn-E script fills them when no story is found; and any blank can be
filled by hand with `fill`."""
from __future__ import annotations
from .reader import read_story

JOB_MOTIF = {"draw": "cycle", "sing": "cycle", "follow": "chain", "carry": "chain", "walk": "chain", "ask": "branch", "build": "branch",
             "observe": "hub", "listen": "hub", "inspect": "tangle", "consume": "tangle", "wait": "scatter"}
PLACE_WORDS = {"scatter": ["the open field", "the scattered ground", "the quiet lot"], "chain": ["the long road", "the narrow bridge", "the hallway"],
               "branch": ["the crossroads", "the fork", "the many doors"], "hub": ["the square", "the meeting place", "the round room"],
               "cycle": ["the loop", "the ring road", "the carousel"], "tangle": ["the tangle", "the knotted market", "the maze"]}
DEFAULT_MOTIFS = ["scatter", "chain", "cycle", "branch", "hub", "tangle"]
VERBS = {"draw": "draws", "ask": "asks", "observe": "watches", "listen": "listens", "follow": "follows", "inspect": "looks closely",
         "consume": "takes it in", "carry": "carries something", "walk": "walks", "sing": "sings", "build": "builds", "wait": "waits"}


def _caption(beat, who, motif, place):
    lines = {"arrival": f"{who} arrives at {place}.", "party": f"Everyone gathers at {place}.", "credits": "",
             "problem": f"{who} cannot get through {place}.", "turn": f"{who} finds another way out of {place}."}
    return lines.get(beat, f"{who} reaches {place}.")


def make_script(structures, cast: dict, seconds: float, sections=None, credits_seconds: float = 8.0, credits=None, fill=None,
                seed: int = 0) -> dict:
    """structures: list of structure dicts (may be empty). cast: name -> Report. seconds: length of the song.
    sections: optional boundary times in seconds (for example from the remixer). credits: names to roll (none by default).
    fill: optional hand-filled blanks, {scene index: {"place":..., "caption":..., "who":[...], "seconds":...}}."""
    if seconds <= credits_seconds + 6:
        raise ValueError("the song is too short for a story")
    story = read_story(structures) if structures else {"found": False, "pages": [], "problem": None, "dominant": None}
    motifs = [p["motif"] for p in story["pages"]] if story["found"] else DEFAULT_MOTIFS
    weights = [p["weight"] for p in story["pages"]] if story["found"] else [1.0] * len(motifs)
    problem = story["problem"] if story["found"] else 3
    names = list(cast) or ["someone"]
    scenes = [{"beat": "arrival", "motif": motifs[0], "weight": 1.0}]
    for i, (m, w) in enumerate(zip(motifs, weights)):
        beat = "problem" if i == problem else ("turn" if i == problem + 1 else "journey")
        scenes.append({"beat": beat, "motif": m, "weight": w, "page": i if story["found"] else None})
    scenes += [{"beat": "party", "motif": "hub", "weight": 1.2}, {"beat": "credits", "motif": "scatter", "weight": 0.0}]
    body = seconds - credits_seconds
    total_w = sum(s["weight"] for s in scenes[:-1])
    t = 0.0
    for k, s in enumerate(scenes[:-1]):
        s["start"] = t; t += body * s["weight"] / total_w; s["end"] = t
    scenes[-1].update(start=body, end=seconds)
    if sections:                                                          # a scene change lines up with a change in the music
        bounds = sorted(b for b in sections if 0 < b < body)
        for k in range(1, len(scenes) - 1):
            span = scenes[k]["end"] - scenes[k]["start"]
            near = min(bounds, key=lambda b: abs(b - scenes[k]["start"]), default=None)
            if near is not None and abs(near - scenes[k]["start"]) < 0.3 * span:
                scenes[k]["start"] = scenes[k - 1]["end"] = near
    used = {}
    for k, s in enumerate(scenes):
        words = PLACE_WORDS[s["motif"]]
        used[s["motif"]] = used.get(s["motif"], 0) + 1
        s["place"] = words[(used[s["motif"]] - 1 + seed) % len(words)]
        if s["beat"] == "party":
            s["place"] = "the party"
        if s["beat"] == "credits":
            s["place"] = "the end"
        # who is in the scene: characters whose jobs suit the place always come; others come on the character's own rhythm
        s["who"] = [n for n in names if any(JOB_MOTIF.get(j) == s["motif"] for j in cast[n].jobs)] if cast else []
        if s["beat"] in ("arrival", "party", "credits"):
            s["who"] = list(names)
        elif not s["who"]:
            s["who"] = [names[(k + seed) % len(names)]]
        lead = s["who"][0] if s["who"] else names[0]
        s["caption"] = _caption(s["beat"], lead, s["motif"], s["place"])
        s["credits"] = list(credits or []) if s["beat"] == "credits" else []
    for k, f in (fill or {}).items():
        if not 0 <= k < len(scenes):
            raise ValueError(f"scene {k} does not exist")
        scenes[k].update({a: b for a, b in f.items() if a in ("place", "caption", "who", "motif")})
        if "seconds" in f:
            scenes[k]["end"] = scenes[k]["start"] + f["seconds"]
    for i in range(len(scenes) - 1):
        if scenes[i]["end"] > scenes[i + 1]["start"] + 1e-9:
            raise ValueError("hand-filled times overlap the next scene")
    return {"story_found": story["found"], "dominant": story.get("dominant"), "source": "structures" if story["found"] else "default Pawn-E script",
            "scenes": scenes, "seconds": seconds}


def script_events(script: dict, cast: dict) -> dict:
    """What each character experienced in the film, ready for cast.learn(). A job done in a place of its motif goes well (+1);
    a job tried in a place that does not suit it goes badly (-1) only in the problem scene; characters in a scene see each other's jobs."""
    out = {n: [] for n in cast}
    for s in script["scenes"]:
        if s["beat"] == "credits":
            continue
        for n in s["who"]:
            if n not in cast:
                continue
            jobs = cast[n].jobs
            suited = [j for j in jobs if JOB_MOTIF.get(j) == s["motif"]]
            if suited:
                res = -1 if s["beat"] == "problem" else 1
                out[n].append({"job": suited[0], "result": res, "place": s["place"], "met": [m for m in s["who"] if m != n]})
            else:
                out[n].append({"place": s["place"], "met": [m for m in s["who"] if m != n]})
            seen = [(m, j) for m in s["who"] if m != n and m in cast for j in cast[m].jobs] if s["beat"] not in ("arrival", "party") else []
            if seen:
                out[n].append({"saw": seen})
            if s["beat"] == "turn" and jobs:
                out[n].append({"note": f"found another way out of {s['place']}"})
    return out
