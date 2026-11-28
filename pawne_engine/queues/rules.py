# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""New rules come from the relations a worker travels (owner: D19). A worker is one of the art characters in the five-dimensional world and
moves along the relationship lines. When it travels a line between two art units, that relation becomes a candidate rule in its personal
grammar. The rule produces the two art units at either end of the line and the story objects the seed paired with them. The kind of rule is
the kind of relation, as the engine read it: touch, inside, above (from the art picture) or link (from the structure picture)."""


def page_relations(page_name, art, page):
    """every relationship line of one art page, as pairs of art unit ids. page: the five-dimensional Page built on that art."""
    cid = lambda i: f"{page_name}:char{page.chars[i]['id']}"
    out = []
    for a, b in page.art_edges:
        out.append({"kind": "touch", "a": cid(a), "b": cid(b), "level": "character"})
    for a, b, k in page.relations:
        out.append({"kind": k, "a": cid(a), "b": cid(b), "level": "character"})
    for a, b in page.links:
        out.append({"kind": "link", "a": cid(a), "b": cid(b), "level": "character"})
    for r in art["relations"]:                                     # the part-level lines inside and between characters
        out.append({"kind": r["kind"], "a": f"{page_name}:part{art['parts'][r['a']]['id']}", "b": f"{page_name}:part{art['parts'][r['b']]['id']}", "level": "part"})
    return out


def rule_from_relation(rel, pairs):
    """pairs: the layout's [{object, text, art, place}]. -> rule dict for Grammar.add"""
    texts = [p["text"] for p in pairs if p["art"] in (rel["a"], rel["b"])]
    return {"id": f"{rel['kind']}:{rel['a']}~{rel['b']}", "kind": rel["kind"], "from": [rel["a"], rel["b"]], "art": [rel["a"], rel["b"]], "produces": texts}
