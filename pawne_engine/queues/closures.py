# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Closure extraction. The owner's rules (decision D7):
  * every single emoji is a closure
  * anything inside ( ), [ ] or { } is a closure (the brackets included), wherever they open and close, across lines
  * anything inside double quotes or single quotes is a closure (the quotes included)
  * things joined by a period are one unit (word.word.word, a.b)
  * < and > are left alone for now
Every closure and every sub-closure is extracted as its own object: "( a b c )" gives four.
Each object keeps its text, its span in the source, its kind, and the closure it sits inside (parent), so nesting is never lost.
Owner, second pass: underscores join like periods (END_OF_TRANSMISSION is one unit); /* ... */ is a closure; a plain sentence (words on one line
ending with a period) is one closure; anything standing on its own (a word, or an operator such as = == > < -> + ∴ :) is an endpoint: a single
unit, not a closure. Endpoints are extracted wherever they stand, inside closures too, with the closure they sit in as parent.
Anything still not covered is listed as 'uncovered' in the record."""
import re

OPEN = {"(": ")", "[": "]", "{": "}"}
CLOSE = {v: k for k, v in OPEN.items()}
_W = r"[\w\u2080-\u209c]"                                    # word characters plus subscript digits and letters
_WN = r"[^\W_]|[\u2080-\u209c]"                                 # a word character that is not an underscore
_DOTTED = re.compile(r"(?:" + _WN + r")+(?:[._-](?:" + _WN + r")+)+")  # word.word, word_word, word-word with no spaces (owner: these join; spacing matters)


def _pict(c):
    o = ord(c)
    return (0x1F300 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or 0x1F000 <= o <= 0x1F2FF or 0x2B00 <= o <= 0x2BFF
            or o in (0x203C, 0x2049, 0x2122, 0x2139, 0x2194, 0x2195, 0x21A9, 0x21AA, 0x231A, 0x231B, 0x2328, 0x23CF, 0x24C2, 0x3030, 0x303D, 0x3297, 0x3299))


_SENTENCE = re.compile(r"(?<![\w.])(?:[^\W\d_][\w'-]*[ \t]+)+[^\W\d_][\w'-]*\.(?![\w])")   # two or more words, one line, closing period
_OPS = re.compile(r"==|!=|<=|>=|->|=>|\+\+|--|\.\.\.|[^\s\w(){}\[\]\"']")   # any other single symbol (∞, ×, ∴, ., ,) stands on its own


def _emoji_spans(text):
    """one span per emoji, with its variation selector, skin tone and zero-width-joiner sequence kept together"""
    out, i, n = [], 0, len(text)
    while i < n:
        if _pict(text[i]):
            a = i; i += 1
            while i < n:
                o = ord(text[i])
                if o == 0xFE0F or 0x1F3FB <= o <= 0x1F3FF or 0xE0020 <= o <= 0xE007F:
                    i += 1
                elif o == 0x200D and i + 1 < n and _pict(text[i + 1]):
                    i += 2
                else:
                    break
            out.append((a, i))
        else:
            i += 1
    return out


def extract(text):
    objs = []

    def add(kind, a, b, parent):
        o = {"id": f"c{len(objs):03d}", "kind": kind, "text": text[a:b], "span": [a, b], "parent": parent}
        objs.append(o); return o["id"]

    # brackets and quotes, with nesting, in one pass; quotes are not opened inside other quotes
    stack, quote, unmatched = [], None, []
    for i, ch in enumerate(text):
        if quote is not None:
            if ch == quote[0] and (i == 0 or text[i - 1] != "\\"):
                q, a = quote; quote = None
                pid = stack[-1][2] if stack else None
                objs.append({"id": None, "kind": "quote", "_a": a, "_b": i + 1, "_parent_ref": pid})
            continue
        if ch in ('"', "'"):
            quote = (ch, i); continue
        if text.startswith("/*", i):
            stack.append(("/*", i, f"pending{i}")); continue
        if text.startswith("*/", i) and stack and stack[-1][0] == "/*":
            o, a, ref = stack.pop()
            objs.append({"id": None, "kind": "comment", "_a": a, "_b": i + 2, "_parent_ref": stack[-1][2] if stack else None, "_ref": ref}); continue
        if ch == "/" and i > 0 and text[i - 1] == "*":
            continue
        if ch in OPEN:
            stack.append((ch, i, f"pending{i}"))
        elif ch in CLOSE:
            if stack and stack[-1][0] == CLOSE[ch]:
                o, a, ref = stack.pop()
                objs.append({"id": None, "kind": "bracket" + o + ch, "_a": a, "_b": i + 1, "_parent_ref": stack[-1][2] if stack else None, "_ref": ref})
            else:
                unmatched.append(i)
    unmatched += [a for _, a, _ in stack]
    if quote is not None:
        unmatched.append(quote[1])
    spans = [o for o in objs]; objs.clear()
    # emoji (one grapheme each) and dotted units
    extra = []
    for a, b in _emoji_spans(text):
        extra.append(("emoji", a, b))
    for m in _DOTTED.finditer(text):
        extra.append(("dotted", m.start(), m.end()))
    # plain sentences (owner): words on one line ending with a period are one closure
    for m in _SENTENCE.finditer(text):
        extra.append(("sentence", m.start(), m.end()))
    # order by start, longer first, then give each its innermost enclosing bracket/quote as parent
    allspans = [(s["kind"], s["_a"], s["_b"]) for s in spans] + extra
    allspans.sort(key=lambda k: (k[1], -(k[2] - k[1])))
    placed = []
    for kind, a, b in allspans:
        parent = None
        for p in reversed(placed):
            if p["span"][0] <= a and b <= p["span"][1] and (p["span"][0], p["span"][1]) != (a, b) and p["kind"] not in ("emoji", "dotted"):
                parent = p["id"]; break
        oid = add(kind, a, b, parent); placed.append(objs[-1])
    unit_spans = [o["span"] for o in objs if o["kind"] in ("emoji", "dotted")]
    marks = [(o["span"][0], o["kind"]) for o in objs if o["kind"].startswith("bracket") or o["kind"] in ("comment", "quote")]
    marks += [(o["span"][1] - 1, o["kind"]) for o in objs if o["kind"].startswith("bracket") or o["kind"] in ("quote",)]
    marks += [(o["span"][1] - 2, "comment") for o in objs if o["kind"] == "comment"] + [(o["span"][0] + 1, "comment") for o in objs if o["kind"] == "comment"] + [(o["span"][1] - 1, "comment") for o in objs if o["kind"] == "comment"]
    mark_pos = {a for a, _ in marks}
    inside = lambda a, b: any(x <= a and b <= y for x, y in unit_spans)
    emoji_cells = {i for o in objs if o["kind"] == "emoji" for i in range(o["span"][0], o["span"][1])}
    boundary = lambda i: text[i].isspace() or text[i] in "()[]{}\"'" or i in emoji_cells or i in mark_pos
    runs, i, n = [], 0, len(text)
    while i < n:                                                   # owner: spaces decide where a new endpoint starts
        if boundary(i):
            i += 1; continue
        a = i
        while i < n and not boundary(i):
            i += 1
        runs.append((a, i))
    for a, b in runs:
        if inside(a, b):
            continue
        parent = None
        for p in sorted([o for o in objs if o["kind"] not in ("emoji", "dotted", "endpoint")], key=lambda o: o["span"][1] - o["span"][0]):
            if p["span"][0] <= a and b <= p["span"][1]:
                parent = p["id"]; break
        objs.append({"id": f"c{len(objs):03d}", "kind": "endpoint", "text": text[a:b], "span": [a, b], "parent": parent})
    # owner: anything with no space between is also one unit, alongside every closure inside it (f(1), two emoji touching, while( x ))
    atoms = [o for o in objs if o["kind"] in ("emoji", "endpoint", "quote", "comment") or o["kind"].startswith("bracket")]
    by_start = {}
    for o in atoms:
        by_start.setdefault((o["parent"], o["span"][0]), []).append(o)
    seen = set()
    for o in sorted(atoms, key=lambda o: o["span"][0]):
        if o["id"] in seen:
            continue
        chain = [o]
        while True:
            nxt = by_start.get((chain[-1]["parent"], chain[-1]["span"][1]))
            if not nxt:
                break
            chain.append(max(nxt, key=lambda q: q["span"][1]))
        if len(chain) > 1:
            seen.update(q["id"] for q in chain)
            a2, b2 = chain[0]["span"][0], chain[-1]["span"][1]
            objs.append({"id": f"c{len(objs):03d}", "kind": "joined", "text": text[a2:b2], "span": [a2, b2], "parent": chain[0]["parent"]})
    covered = sorted((o["span"][0], o["span"][1]) for o in objs)
    uncovered, pos = [], 0
    for a, b in covered:
        if a > pos and text[pos:a].strip():
            uncovered.append({"span": [pos, a], "text": text[pos:a]})
        pos = max(pos, b)
    if text[pos:].strip():
        uncovered.append({"span": [pos, len(text)], "text": text[pos:]})
    return {"objects": objs, "unmatched_brackets": unmatched, "uncovered": uncovered}
