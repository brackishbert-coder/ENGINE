# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Read a drawing as a map of places, links, containment and writing. See __init__ for the idea."""
from __future__ import annotations
import math
import numpy as np
from PIL import Image, ImageDraw

from .page import load_page, ink_mask
from .pixels import label, dilate

DEFAULTS = {
    "max_side": 760,        # the picture is shrunk to this before reading
    "gap": 3,               # ink gaps up to about twice this many pixels are treated as closed
    "min_place": 0.0009,    # smallest place, as a share of the sheet
    "max_place": 0.55,      # a place larger than this is the table or the sheet itself
    "min_contact": 10,      # wall length (pixels) that counts as a shared wall
    "max_nodes": 18,        # keep the most important marks only
    "find_sheet": True,
    "stroke_links": True,   # find lines that join letters, words and shapes (see strokes.py)
}

COLOURS = {"black": (25, 25, 30), "purple": (110, 30, 130), "blue": (35, 50, 170), "teal": (30, 150, 160),
           "green": (50, 150, 60), "yellow": (235, 210, 30), "orange": (235, 130, 30), "red": (200, 40, 40),
           "pink": (225, 90, 160), "grey": (130, 130, 130)}
NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
                "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def colour_name(rgb):
    best, d = "black", 1e9
    for k, v in COLOURS.items():
        dd = sum((float(rgb[i]) - v[i]) ** 2 for i in range(3))
        if dd < d:
            best, d = k, dd
    return best


def _words(n):
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else str(n)


def _props(labels, count):
    ys, xs = np.nonzero(labels > 0)
    lab = labels[ys, xs]
    area = np.bincount(lab, minlength=count + 1).astype(float)
    cy = np.bincount(lab, ys, minlength=count + 1) / np.maximum(area, 1)
    cx = np.bincount(lab, xs, minlength=count + 1) / np.maximum(area, 1)
    big = 10 ** 9
    y0 = np.full(count + 1, big); y1 = np.full(count + 1, -1); x0 = np.full(count + 1, big); x1 = np.full(count + 1, -1)
    np.minimum.at(y0, lab, ys); np.maximum.at(y1, lab, ys); np.minimum.at(x0, lab, xs); np.maximum.at(x1, lab, xs)
    return area, cx, cy, x0, y0, x1, y1


def _writing_groups(ink_labels, n_ink, shape):
    """Group small ink pieces that stand in a row into words and lines. Returns a list of dicts."""
    H, W = shape
    area, cx, cy, x0, y0, x1, y1 = _props(ink_labels, n_ink)
    pieces = []
    for i in range(1, n_ink + 1):
        w, h = x1[i] - x0[i] + 1, y1[i] - y0[i] + 1
        if 0.008 * H <= h <= 0.07 * H and w <= 0.07 * W and area[i] <= 0.012 * H * W and area[i] / (w * h) < 0.9:
            pieces.append(i)
    pieces.sort(key=lambda i: (x0[i]))
    used, groups = set(), []
    for i in pieces:
        if i in used:
            continue
        stack, members = [i], []
        used.add(i)
        while stack:
            p = stack.pop(); members.append(p)
            hp = y1[p] - y0[p] + 1
            for q in pieces:
                if q in used:
                    continue
                hq = y1[q] - y0[q] + 1
                hh = max(hp, hq)
                gap = max(x0[q] - x1[p], x0[p] - x1[q], 0)
                dv = abs(cy[p] - cy[q])
                if gap <= 1.1 * hh and dv <= 0.7 * hh and 0.45 <= hp / hq <= 2.2:
                    used.add(q); stack.append(q)
        if len(members) >= 2:
            gx0 = min(x0[m] for m in members); gx1 = max(x1[m] for m in members)
            gy0 = min(y0[m] for m in members); gy1 = max(y1[m] for m in members)
            groups.append({"pieces": members, "box": [int(gx0), int(gy0), int(gx1), int(gy1)],
                           "cx": float((gx0 + gx1) / 2), "cy": float((gy0 + gy1) / 2), "letters": len(members)})
    return groups


def read_doodle(path, **options):
    """Returns a dict: {'size', 'places', 'writing', 'links', 'report', 'sheet'}; interpret_to_structure() turns it into the film maker's JSON."""
    o = dict(DEFAULTS); o.update(options)
    a, info = load_page(path, o["max_side"], o["find_sheet"])
    H, W = a.shape[:2]
    ink, paper = ink_mask(a)
    if o.get("mask_to_paper", True) and info.get("paper_mask") is not None:
        ink &= info["paper_mask"]                                   # ink counts only on the paper, not on what the paper lies on
    ink_labels, n_ink = label(ink, 8)
    closed = dilate(ink, o["gap"])
    bg_labels, n_bg = label(~closed, 4)
    area, cx, cy, x0, y0, x1, y1 = _props(bg_labels, n_bg)
    touches = set(np.unique(np.concatenate([bg_labels[0], bg_labels[-1], bg_labels[:, 0], bg_labels[:, -1]])).tolist())
    sheet_area = float(H * W)
    keep = [i for i in range(1, n_bg + 1)
            if i not in touches and o["min_place"] * sheet_area <= area[i] <= o["max_place"] * sheet_area]
    # who touches whom: look a few pixels across the ink in both directions
    contact = {}
    reach = o["gap"] * 2 + 6
    for s in range(1, reach + 1):
        for A, B in ((bg_labels[:, :-s], bg_labels[:, s:]), (bg_labels[:-s, :], bg_labels[s:, :])):
            m = (A > 0) & (B > 0) & (A != B)
            if m.any():
                codes, counts = np.unique(np.minimum(A[m], B[m]).astype(np.int64) * (n_bg + 1) + np.maximum(A[m], B[m]), return_counts=True)
                for c, k in zip(codes.tolist(), counts.tolist()):
                    key = (c // (n_bg + 1), c % (n_bg + 1))
                    contact[key] = contact.get(key, 0) + k
    # perimeter and shape for each kept place
    places = []
    for i in keep:
        box = (int(x0[i]), int(y0[i]), int(x1[i]), int(y1[i]))
        sub = bg_labels[box[1]:box[3] + 1, box[0]:box[2] + 1] == i
        edge = sub & ~(np.pad(sub, 1)[1:-1, :-2] & np.pad(sub, 1)[1:-1, 2:] & np.pad(sub, 1)[:-2, 1:-1] & np.pad(sub, 1)[2:, 1:-1])
        per = max(int(edge.sum()), 1)
        circ = 4 * math.pi * area[i] / (per * per)
        fill = area[i] / float((box[2] - box[0] + 1) * (box[3] - box[1] + 1))
        shape = "round" if circ > 0.62 else ("box" if fill > 0.8 else "shape")
        ring = dilate(sub, o["gap"] * 2 + 4) & ~sub
        ring_ink = ink[box[1]:box[3] + 1, box[0]:box[2] + 1] & ring
        colour = "black"
        if ring_ink.sum() > 5:
            colour = colour_name(np.median(a[box[1]:box[3] + 1, box[0]:box[2] + 1][ring_ink], axis=0))
        places.append({"region": i, "box": list(box), "cx": float(cx[i]), "cy": float(cy[i]), "area": float(area[i] / sheet_area),
                       "shape": shape, "colour": colour, "inner_marks": 0})
    writing = _writing_groups(ink_labels, n_ink, (H, W))
    for g in writing:
        g["colour"] = "black"
        sel = np.isin(ink_labels[g["box"][1]:g["box"][3] + 1, g["box"][0]:g["box"][2] + 1], g["pieces"])
        if sel.any():
            g["colour"] = colour_name(np.median(a[g["box"][1]:g["box"][3] + 1, g["box"][0]:g["box"][2] + 1][sel], axis=0))
        r = int(bg_labels[min(H - 1, int(g["cy"])), min(W - 1, int(g["cx"]))])
        if r == 0:                                           # on ink: look at the surrounding paper
            around = bg_labels[max(0, int(g["cy"]) - 6):int(g["cy"]) + 7, max(0, int(g["cx"]) - 6):int(g["cx"]) + 7]
            vals = around[around > 0]
            r = int(np.bincount(vals).argmax()) if len(vals) else 0
        g["inside"] = r if r in keep else 0
        g["text"] = None
    for p in places:
        p["inner_marks"] = sum(g["letters"] for g in writing if g["inside"] == p["region"])
    links = [(a_, b_, c) for (a_, b_), c in contact.items() if a_ in keep and b_ in keep and c >= o["min_contact"]]
    letters, stroke_links = [], []
    if o["stroke_links"]:
        from .strokes import find_stroke_links
        letters, stroke_links = find_stroke_links(ink, (H, W), places, writing, keep, bg_labels)
    report = {"ink_pieces": int(n_ink), "paper_regions": int(n_bg), "places_kept": len(places), "writing_groups": len(writing),
              "letters_in_groups": int(sum(g["letters"] for g in writing)), "shared_walls": len(links), "single_letters": len(letters), "line_links": len(stroke_links),
              "ink_share": round(float(ink.mean()), 4), "sheet_found": info["sheet_found"]}
    return {"size": [W, H], "places": places, "writing": writing, "links": links, "letters": letters, "stroke_links": stroke_links, "report": report, "sheet": a, "ink": ink,
            "labels": bg_labels, "options": o}


def _describe_place(p, number):
    marks = p["inner_marks"]
    base = {"round": "a round place", "box": "a box", "shape": "a closed shape"}[p["shape"]]
    s = f"{p['colour']} {base[2:]}" if base.startswith("a ") else base
    s = ("an " if s[0] in "aeiou" else "a ") + s
    return s + (f" with {_words(marks)} letters inside" if marks else "")


def interpret_to_structure(result, title="A drawing"):
    """The film maker's structure JSON: nodes (id, label, say, note), edges (from, to), plus geometry and the readouts."""
    o = result["options"]; places, writing, links = result["places"], result["writing"], result["links"]
    cand = []
    for k, p in enumerate(places):
        cand.append({"kind": "place", "ref": p, "weight": p["area"] * 100 + 1 + 0.05 * p["inner_marks"]})
    for k, g in enumerate(writing):
        cand.append({"kind": "writing", "ref": g, "weight": 0.6 + 0.12 * g["letters"]})
    letters = result.get("letters", []); stroke_links = result.get("stroke_links", [])
    for k, m in enumerate(letters):
        cand.append({"kind": "letter", "ref": m, "weight": 0.7})
    joined = {key for l in stroke_links for key in (l["a"], l["b"])}                  # a mark that a drawn line reaches is worth keeping
    def key_of(c):
        r = c["ref"]
        return ("place", r["region"]) if c["kind"] == "place" else ("writing", writing.index(r)) if c["kind"] == "writing" else ("letter", letters.index(r))
    for c in cand:
        if key_of(c) in joined:
            c["weight"] += 3.0
    cand.sort(key=lambda c: -c["weight"])
    chosen = cand[:o["max_nodes"]]
    chosen.sort(key=lambda c: (c["ref"]["cy"] // 60, c["ref"]["cx"]))            # reading order: top to bottom, then left to right
    ids, nodes, count = {}, [], {"place": 0, "writing": 0, "letter": 0}
    for c in chosen:
        count[c["kind"]] += 1
        nid = f"n{len(nodes)}"
        ids[(c["kind"], id(c["ref"]))] = nid
        if c["kind"] == "place":
            desc = _describe_place(c["ref"], count["place"])
            label_ = f"place {count['place']}"
            node = {"id": nid, "label": label_, "say": f"place {_words(count['place'])}, {desc}", "note": desc, "kind": "place",
                    "box": c["ref"]["box"], "colour": c["ref"]["colour"]}
        elif c["kind"] == "letter":
            g = c["ref"]
            node = {"id": nid, "label": f"mark {count['letter']}", "say": "a single mark", "note": "a single mark", "kind": "writing", "box": g["box"], "colour": "black"}
        else:
            g = c["ref"]
            desc = g["text"] if g.get("text") else f"writing, {_words(g['letters'])} marks"
            label_ = g["text"] if g.get("text") else f"writing {count['writing']}"
            node = {"id": nid, "label": label_, "say": desc, "note": desc, "kind": "writing", "box": g["box"], "colour": g["colour"]}
        nodes.append(node)
    by_region = {c["ref"]["region"]: ids[("place", id(c["ref"]))] for c in chosen if c["kind"] == "place"}
    by_key = {key_of(c): ids[(c["kind"], id(c["ref"]))] for c in chosen}
    edges, seen = [], set()

    def add(a, b, why):
        if a != b and (a, b) not in seen and (b, a) not in seen:
            seen.add((a, b)); edges.append({"from": a, "to": b, "why": why})
    neighbours = {}
    for a_, b_, c in links:
        neighbours.setdefault(a_, set()).add(b_); neighbours.setdefault(b_, set()).add(a_)
    for a_, b_, c in links:
        if a_ in by_region and b_ in by_region:
            if len(neighbours[b_]) == 1:
                add(by_region[a_], by_region[b_], "inside")
            elif len(neighbours[a_]) == 1:
                add(by_region[b_], by_region[a_], "inside")
            else:
                add(by_region[a_], by_region[b_], "shares a wall")
    for l in stroke_links:                                                              # a line drawn from one mark to another
        if l["a"] in by_key and l["b"] in by_key:
            add(by_key[l["a"]], by_key[l["b"]], "joined by a line")
    for c in chosen:
        if c["kind"] == "writing":
            nid = ids[("writing", id(c["ref"]))]
            r = c["ref"]["inside"]
            if r in by_region:
                add(by_region[r], nid, "written inside")
    # anything left alone joins its nearest neighbour, when one is close
    W, H = result["size"]; near = 0.25 * max(W, H)
    linked = {n for e in edges for n in (e["from"], e["to"])}
    pos = {ids[(c["kind"], id(c["ref"]))]: (c["ref"]["cx"], c["ref"]["cy"]) for c in chosen}
    for nid in [n["id"] for n in nodes if n["id"] not in linked]:
        best, d = None, 1e9
        for other, (ox, oy) in pos.items():
            if other != nid:
                dd = math.hypot(pos[nid][0] - ox, pos[nid][1] - oy)
                if dd < d:
                    best, d = other, dd
        if best is not None and d <= near:
            add(nid, best, "close by")
    report = dict(result["report"]); report.update(nodes=len(nodes), edges=len(edges))
    return {"title": title, "transcribed_by": "the doodle interpreter (pawne_engine.doodle_reader), no language model", "nodes": nodes,
            "edges": edges, "readouts": report}


def overlay(result, structure, path):
    """A picture of what was read: the sheet with every chosen place and writing group boxed and numbered."""
    a = result["sheet"].copy()
    ink = result["ink"]
    a[ink] = (a[ink] * 0.35).astype(np.uint8)
    im = Image.fromarray(a); d = ImageDraw.Draw(im)
    pal = {"place": (255, 60, 60), "writing": (40, 140, 255)}
    pos = {}
    for n in structure["nodes"]:
        x0, y0, x1, y1 = n["box"]
        d.rectangle((x0, y0, x1, y1), outline=pal[n["kind"]], width=2)
        d.text((x0 + 3, y0 + 2), n["id"], fill=pal[n["kind"]])
        pos[n["id"]] = ((x0 + x1) / 2, (y0 + y1) / 2)
    for e in structure["edges"]:
        d.line((*pos[e["from"]], *pos[e["to"]]), fill=(0, 170, 0), width=2)
    im.save(path)
