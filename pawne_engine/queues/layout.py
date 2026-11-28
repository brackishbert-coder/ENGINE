# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Starting layout (owner: decisions D2, D13). Art units are mapped to story objects by the seed alone, then each pair is placed at a
seed-derived location on the map. Same seed, same layout. Nothing here looks at nesting or relations: whether the art's relations and the
story's relations come to line up is left to the run, and only measured (readout), never used."""
import random


def art_units(pages):
    """pages: [(page_name, read_page result)] -> one unit per character and one per part, each with its page, its id and its parent."""
    units = []
    for name, art in pages:
        for c in art["characters"]:
            units.append({"art": f"{name}:char{c['id']}", "page": name, "kind": "character", "parent": None, "colour": list(c["main"])})
        for p in art["parts"]:
            units.append({"art": f"{name}:part{p['id']}", "page": name, "kind": "part", "parent": f"{name}:char{p['char']}" if p.get("char") is not None else None, "colour": list(p["colour"])})
    return units


def layout(story_objects, units, places, seed):
    """story_objects: closures.extract(...)["objects"]; places: list of place names a thing can be set at.
    -> list of {object, art, place}. CHOICE C7: units are shuffled by the seed and dealt to the objects in order, starting over if there are
    more objects than units. CHOICE C5: the pairs are shuffled by the seed and dealt across the places in turn."""
    r = random.Random(seed)
    pool = units[:]; r.shuffle(pool)
    pairs = [{"object": o["id"], "text": o["text"], "art": pool[i % len(pool)]["art"]} for i, o in enumerate(story_objects)]
    order = list(range(len(pairs))); r.shuffle(order)
    spots = places[:]; r.shuffle(spots)
    for k, i in enumerate(order):
        pairs[i]["place"] = spots[k % len(spots)]
    return pairs
