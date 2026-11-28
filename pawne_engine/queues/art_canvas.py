# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""One canvas for all the art (owner D62): the pictures read separately are laid side by side as one page, so every piece is in the same
art world at once and the art machines can combine across it. Drawing only; the world reads each picture by itself, as before.

Every character and part keeps its name in the world ("art_2:char5", "art_2:part17") as "unit", so the record's readings find it."""


def merge(arts, names, gap_frac=0.06, aspect=1.2):
    """arts: read_page results; names: their page names ("art_1" ...). -> one art dict, the pictures side by side at their own sizes,
    centred in height, padded so the canvas is no wider than aspect x its height (so it fits the panel when drawn)."""
    H = max(a["size"][1] for a in arts); gap = int(gap_frac * H)
    W = sum(a["size"][0] for a in arts) + gap * (len(arts) - 1)
    Hc = int(max(H, W / aspect))
    chars, parts, rels, palette = [], [], [], []
    x0 = 0
    for a, name in zip(arts, names):
        w, h = a["size"]; dx, dy = x0, (Hc - h) / 2.0
        cmap, pmap = {}, {}
        for c in a["characters"]:
            cmap[c["id"]] = len(chars)
            chars.append(dict(c, id=len(chars), key=len(chars), unit=f"{name}:char{c['id']}", page=name,
                              centroid=(c["centroid"][0] + dx, c["centroid"][1] + dy),
                              bbox=(c["bbox"][0] + dx, c["bbox"][1] + dy, c["bbox"][2] + dx, c["bbox"][3] + dy)))
        for p in a["parts"]:
            pmap[p["id"]] = len(parts)
            q = dict(p, id=len(parts), unit=f"{name}:part{p['id']}", page=name, char=cmap.get(p.get("char")) if p.get("char") is not None else None,
                     centroid=(p["centroid"][0] + dx, p["centroid"][1] + dy),
                     bbox=(p["bbox"][0] + dx, p["bbox"][1] + dy, p["bbox"][2] + dx, p["bbox"][3] + dy))
            if "polygon" in p:
                q["polygon"] = [(x + dx, y + dy) for x, y in p["polygon"]]
            if "paths" in p:
                q["paths"] = [[(x + dx, y + dy) for x, y in path] for path in p["paths"]]
            parts.append(q)
        for c in chars[len(chars) - len(a["characters"]):]:
            c["parts"] = [pmap[i] for i in c["parts"] if i in pmap]
        for r in a["relations"]:
            rels.append(dict(r, a=pmap[r["a"]], b=pmap[r["b"]]))
        palette += list(a.get("palette", []))
        x0 += w + gap
    return {"canvas": "one", "size": (W, Hc), "characters": chars, "parts": parts, "relations": rels, "palette": palette}
