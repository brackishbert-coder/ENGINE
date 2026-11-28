# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Cutting a story into fragments and comparing a fragment with a grammar's own literals. No story or grammar text lives here."""
import re
from difflib import SequenceMatcher

PARSE, AMBIG = 0.85, 0.45
_FOLD = {"🦒": "giraffe", "😴": "sleep", "💭": "thought", "🌎": "world", "👽": "alien", "💻": "computer", "📡": "dish", "👁": "eye", "👋": "wave",
         "∞": "inf", "∴": "therefore", "×": "x", "🛌": "bed", "🫦": "lips", "❤": "heart", "🧡": "heart"}
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙ", "0123456789n")


def cut_story(text):
    """One fragment per non-empty line. Lines that only open or close a block or a comment ({ } /* */) carry no content and are dropped."""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or re.fullmatch(r"[{}\[\]();/*]*", s) and not re.search(r"\w", s):
            continue
        out.append(s)
    return [{"id": f"story:{i:02d}", "text": s} for i, s in enumerate(out)]


def ascii_text(s):
    for k, v in _FOLD.items():
        s = s.replace(k, f" {v} ")
    s = s.translate(_SUB).replace("️", "")
    return re.sub(r"\s+", " ", "".join(c for c in s if ord(c) < 128)).strip()


def norm(s):
    s = s.translate(_SUB).replace("️", "")
    return "".join(c for c in s.lower() if c.isalnum() or ord(c) > 0x2000)


def score(fragment, literal):
    a, b = norm(fragment), norm(literal)
    if not a or not b:
        return 0.0
    r = min(len(a), len(b)) / max(len(a), len(b))
    contain = (0.5 + 0.5 * r if a in b else r) if (a in b or b in a) else 0.0     # a fragment wholly inside a rule's literal is a partial fit
    return round(max(SequenceMatcher(None, a, b).ratio(), contain), 3)


def classify(fragment, literals):
    """literals: {rule: literal text}. -> ('parses'|'ambiguous'|'outside', [(rule, score), ...])"""
    sc = sorted(((score(fragment, l), r) for r, l in literals.items()), reverse=True)
    if not sc:
        return "outside", []
    best, rbest = sc[0]
    if best >= PARSE and (len(sc) < 2 or sc[1][0] < best - 0.1):
        return "parses", [(rbest, best)]
    near = [(r, s) for s, r in sc if s >= AMBIG and s >= best - 0.1]
    return ("ambiguous", near) if best >= AMBIG else ("outside", [])


def grammar_literals(path):
    """{rule: text} for the rules of a BNF file that are one plain quoted text (the pieces of the story the grammar writes out)."""
    rules, lit = {}, {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*<([a-z0-9-]+)>\s*::=\s*(.*)$", line.rstrip("\n"))
        if m:
            toks = re.findall(r'<[a-z0-9-]+>|"(?:[^"\\]|\\.)*"', m.group(2)); rules[m.group(1)] = toks
            if toks and all(t.startswith('"') for t in toks) and m.group(1) != "newline":
                lit[m.group(1)] = "".join(t[1:-1] for t in toks)
    return rules, lit
