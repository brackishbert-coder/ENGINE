# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Seeded choices, then a timeline drawn by whichever toolkit is plugged in.

The same files and seed always give the same plan. Arrows from diagram files are shown as questions answered
by their destinations; that is a storytelling choice and is marked as one in the plan.
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
import random

from ..director.toolkit import get_toolkit

MOTIONS = ("orbit", "sweep", "bounce", "spiral")
PALETTE = ("WARM", "CYAN", "YELLOW", "GHOST")


def _rng(*values):
    payload = json.dumps(values, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return random.Random(int.from_bytes(hashlib.sha256(payload).digest(), "big"))


def plan_creative(manifest: dict, structure: dict) -> dict:
    seed = manifest["seed"]
    chapters = []
    for f in manifest["files"]:
        if f["role"] == "audio":
            continue
        r = _rng("chapter", seed, f["role"], f["slot"], f["sha256"])
        chapters.append({"source": f"{f['role']}:{f['slot']}", "name": f["name"], "role": f["role"],
                         "sha256": f["sha256"], "motif": r.randrange(1, 10**7), "motion": r.choice(MOTIONS),
                         "colour": r.choice(PALETTE), "tempo_frames": r.randint(5, 11),
                         "move_x": r.randrange(-70, 91), "move_y": r.randrange(-30, 41),
                         "reveal_frames": r.randint(2, 5)})
    _rng("order", seed, manifest["fingerprint"]).shuffle(chapters)
    questions = []
    for i, e in enumerate(structure["edges"][:24]):
        questions.append({"question": e["from"].split(":")[-1] + "?", "answer": e["to"].split(":")[-1],
                          "source": e["source"]})
    return {"seed": str(seed), "fingerprint": manifest["fingerprint"], "chapters": chapters,
            "questions": questions,
            "notes": {"pictures": "not interpreted; only size and bytes shape the drawn motif",
                      "arrows": "shown as questions answered by their destinations, a storytelling choice"}}


def _glide(d, name, dx, dy, frames, ms, caption=None):
    """Move a sticky group smoothly. Works with any toolkit that follows the offset convention."""
    if caption is not None:
        d.state["caption"] = caption
    x0, y0 = d.state["offset"].get(name, (0, 0))
    for f in range(frames):
        u = (f + 1) / frames
        u = u * u * (3 - 2 * u)
        d.state["offset"][name] = (x0 + dx * u, y0 + dy * u)
        d.push(ms)


def build_director(plan: dict, toolkit="doodle", title="Ten files, one seed"):
    tk = get_toolkit(toolkit)
    seed = int(plan["seed"])
    ink = {"WARM": tk.WARM, "CYAN": tk.CYAN, "YELLOW": tk.YELLOW, "GHOST": tk.GHOST}
    d = tk.Director(title, seed=seed)
    d.group("baseline", [tk.Stroke("baseline", [(28, 388), (688, 388)], tk.DIM, 2, seed)], layer="ink")
    d.draw("baseline", frames=2, ms=100, caption="The files enter the sheet.")
    for j, ch in enumerate(plan["chapters"]):
        r = _rng("shape", seed, ch["sha256"], ch["motif"])
        x, y = 115 + (j % 3) * 205, 155 + ((j // 3) % 3) * 65
        radius, side = 17 + r.randint(0, 12), 10 + r.randint(0, 5)
        pts = []
        for k in range(side + 1):
            a = 2 * math.pi * k / side
            s = 1 + 0.16 * math.sin(3 * a + ch["motif"] % 7)
            pts.append((x + radius * s * math.cos(a), y + radius * s * math.sin(a)))
        name, col = f"source_{j:02d}", ink[ch["colour"]]
        d.group(name, [tk.Stroke(name + "_glyph", pts, col, 3, seed),
                       tk.Label(name + "_label", (x - 30, y + radius + 18), ch["name"][:24], col, kind="small", cost=2)],
                layer="sticky")
        d.draw(name, frames=ch["reveal_frames"], ms=110, caption=f"{ch['source']}: {ch['name']}")
        dx, dy = ch["move_x"] or 14, ch["move_y"] or -8
        m = ch["motion"]
        if m == "bounce":
            dy = abs(dy) + 10
        elif m == "sweep":
            dx = abs(dx) + 14
        elif m == "orbit":
            dy = -abs(dy) - 10
        else:
            dx = -abs(dx) - 10
        _glide(d, name, dx, dy, ch["tempo_frames"], 100, f"A seeded {m} for {ch['name']}.")
    for i, q in enumerate(plan["questions"][:8]):
        y = 95 + i * 35
        nm = f"question_{i}"
        d.group(nm, [tk.Label(nm + "_q", (33, y), q["question"][:18], tk.YELLOW, kind="small", cost=3),
                     tk.Stroke(nm + "_a", [(175, y), (250, y)], tk.CYAN, 2, seed),
                     tk.Label(nm + "_answer", (270, y), q["answer"][:18], tk.INK, kind="small", cost=3)], layer="ink")
        d.draw(nm, frames=3, ms=100, caption="An arrow asks a question in this film.")
    d.hold(600, "")
    return d
