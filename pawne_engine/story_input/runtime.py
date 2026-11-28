# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Imported by the patched simulator. Gives the five workers the story's fragments beside the grammar's rules and records what each worker
does with a fragment it holds. The government decides nothing here: a worker places a fragment under a rule it already knows only when the
fragment parses to that rule; everything else is left in the government's own remainder, which has no way to resolve it."""
import os
from pathlib import Path
from .fragments import cut_story, classify, grammar_literals, ascii_text

TAGS = ("#io+", "#io-", "#ONE", "#ZRO", "#TRASH")
TEXT = {}; _S = {}


def attach(K, RN, RNG, host, grammar_path="grammar_001.bnf"):
    frs = cut_story(Path(os.environ["PAWNE_STORY_TEXT"]).read_text(encoding="utf-8"))
    _, lit = grammar_literals(grammar_path)
    ids = [f["id"] for f in frs]; TEXT.update({f["id"]: f["text"] for f in frs})
    order = ids[:]; RNG.shuffle(order)                                   # dispersed the way the original disperses the rules
    for i, fid in enumerate(order):
        K[i % 5].add(fid)
    _S.update(K=K, host=host, lit=lit, cls={f["id"]: classify(f["text"], lit) for f in frs}, seen=set(), events=[], n=0,
              start={TAGS[k]: sorted(f for f in K[k] if f in TEXT) for k in range(5)}, fragments=frs)
    for k in range(5):
        review(k, 0.0)


def count():
    return len(TEXT)


def speak(fid):
    return ascii_text(TEXT[fid])


def review(worker, time):
    """The worker looks over the fragments it holds against the grammar rules it knows."""
    K, host, tag = _S["K"], _S["host"], TAGS[worker]
    for fid in sorted(f for f in K[worker] if f in TEXT):
        cls, cands = _S["cls"][fid]; known = tuple(r for r, _ in cands if r in K[worker])
        if cls == "parses" and known:
            key = (worker, fid, "bound", known[0])
            if key not in _S["seen"]:
                _S["seen"].add(key); _S["events"].append({"time": round(time, 3), "worker": worker, "fragment": fid, "event": "bound", "rule": known[0]})
            continue
        key = (worker, fid, cls, known)
        if key in _S["seen"]:
            continue
        _S["seen"].add(key); _S["n"] += 1; kind = "ambiguous" if cls == "ambiguous" else "unassigned"
        ev = {"time": round(time, 3), "worker": worker, "fragment": fid, "event": "left", "kind": kind, "candidates": [[r, s] for r, s in cands], "known": list(known)}
        _S["events"].append(ev)
        if host is not None:
            host.remainder.leave(entry_id=f"{tag}:{fid}:{_S['n']}", author=tag, kind=kind,
                                 content={"fragment": TEXT[fid], "reading": cls, "candidates": [[r, s] for r, s in cands], "rules_this_worker_knows": list(known), "time": round(time, 3)},
                                 source_ids=[fid])


def hook_export(host):
    base = host.export
    host.export = lambda: {**base(), "story": export()}


def export():
    return {"format": "pawne.story-run.v1", "fragments": [{"id": f["id"], "text": f["text"], "reading": _S["cls"][f["id"]][0], "candidates": [[r, s] for r, s in _S["cls"][f["id"]][1]]} for f in _S["fragments"]],
            "start": _S["start"], "events": _S["events"], "grammar_literals": _S["lit"]}
