# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Reads the author's grammar (grammar_001.bnf) as it is written: each rule is <name> ::= a sequence of <names> and "quoted text".
Nothing is added to the grammar. expand(name) derives the text of a rule from the rules below it."""
import re
def parse(path):
    rules = {}
    for ln in open(path, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if ln.startswith(";") or "::=" not in ln: continue
        name, rhs = ln.split("::=", 1); name = name.strip().strip("<>")
        seq = []
        for m in re.finditer(r'<([\w-]+)>|"((?:\\.|[^"\\])*)"', rhs):
            if m.group(1): seq.append(("n", m.group(1)))
            else: seq.append(("t", m.group(2).replace('\\"', '"').replace("\\n", "\n")))
        rules[name] = seq
    return rules
RULES = parse("grammar_001.bnf")
def expand(name):
    return "".join(expand(v) if k == "n" else v for k, v in RULES[name])
if __name__ == "__main__":
    doc = expand("document"); src = open("source_001.txt", encoding="utf-8").read()
    print(len(RULES), "rules:", list(RULES))
    norm = lambda s: re.sub(r"\s+", "", s)
    print("derived == source (ignoring whitespace):", norm(doc) == norm(src))
    if norm(doc) != norm(src):
        a, b = norm(doc), norm(src)
        i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b))); print("first difference at", i, repr(a[i-20:i+30]), "|", repr(b[i-20:i+30]))
