# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Each worker's grammar as data, and the one test: does it fit the grammar? (owner: D14, D15; exact fit, D17)
A grammar is a set of rules. The start grammar is read from a BNF file as written. New rules (taken from picture relations, step 4) are added
as rules of their own kind; every rule, whatever its kind, says what it PRODUCES, so the test is the same for all kinds.
Three levels are checked in order: the original grammar, the extended grammar (original plus rules turned in at City Hall), the worker's
personal grammar (the rules it holds itself). Exact fit: an object's text fits when the grammar can produce that exact closure; partial fit is
counted by how many of its sub-closures the grammar can produce. A paired art unit fits when a rule produces that art unit."""
import re
from .closures import extract


def read_bnf(path):
    rules = {}
    for ln in open(path, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if ln.startswith(";") or "::=" not in ln:
            continue
        name, rhs = ln.split("::=", 1); seq = []
        for m in re.finditer(r'<([\w-]+)>|"((?:\\.|[^"\\])*)"', rhs):
            seq.append(("n", m.group(1)) if m.group(1) else ("t", m.group(2).replace('\\"', '"').replace("\\n", "\n")))
        rules[name.strip().strip("<>")] = seq
    return rules


def expand(rules, name, depth=0):
    if depth > 50:
        raise ValueError("rule nesting too deep")
    return "".join(expand(rules, v, depth + 1) if k == "n" else v for k, v in rules[name])


class Grammar:
    """one level of grammar. bnf: {name: sequence}; extra: list of rule dicts {"id", "kind", "produces": [texts], "art": [art unit ids], ...}"""
    def __init__(self, bnf=None, extra=()):
        self.bnf = dict(bnf or {}); self.extra = list(extra); self._cache = None

    def copy(self):
        return Grammar(self.bnf, self.extra)

    def add(self, rule):
        if any(r["id"] == rule["id"] for r in self.extra):
            return False
        self.extra.append(dict(rule)); self._cache = None; return True

    def produced(self):
        """(texts, art units) this grammar can produce: the text of every rule expanded, every closure and sub-closure of those texts,
        and whatever the extra rules produce."""
        if self._cache is None:
            texts, art = set(), set()
            for name in self.bnf:
                t = expand(self.bnf, name); texts.add(t)
                texts.update(o["text"] for o in extract(t)["objects"])
            for r in self.extra:
                for t in r.get("produces", ()):
                    texts.add(t); texts.update(o["text"] for o in extract(t)["objects"])
                art.update(r.get("art", ()))
            self._cache = (texts, art)
        return self._cache


def sub_closures(text):
    return [o["text"] for o in extract(text)["objects"]]


def fit(text, art, grammar):
    """the test against one grammar: whole text, paired art, and how many of the sub-closures are produced"""
    texts, arts = grammar.produced(); subs = sub_closures(text)
    return {"text": text in texts, "art": art in arts if art else None, "sub": sum(1 for s in subs if s in texts), "subs": len(subs)}


def fits_levels(text, art, original, extended, personal):
    """check original, then extended, then personal. -> (level or None, {level: fit})"""
    out = {}
    for lvl, g in (("original", original), ("extended", extended), ("personal", personal)):
        out[lvl] = fit(text, art, g)
    for lvl in ("original", "extended", "personal"):
        if _fits(out[lvl]):
            return lvl, out
    return None, out


def _fits(f):
    return f["text"] and f["art"] is not False      # owner D18: text and paired art must both fit (no paired art: text alone)
