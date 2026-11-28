# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The script stages meetings only: who meets, where, and when. It never says what anyone says.
File format (JSON): {"meetings": [{"time": 40.0, "workers": ["#io+", "#ZRO"], "place": "Duck Pond"}, ...]}
A meeting may name two or more workers; the order they are named in breaks uncertainty ties (decision D5)."""
import json

WORKERS = ("#io+", "#io-", "#ONE", "#ZRO", "#TRASH")


def load_script(path, places):
    d = json.load(open(path, encoding="utf-8")) if path else {"meetings": []}
    out = []
    for i, m in enumerate(d.get("meetings", [])):
        w = list(m["workers"]); t = float(m["time"]); pl = m["place"]
        if len(w) < 2 or len(set(w)) != len(w) or any(x not in WORKERS for x in w):
            raise ValueError(f"meeting {i}: needs two or more different workers from {WORKERS}")
        if pl not in places:
            raise ValueError(f"meeting {i}: unknown place {pl!r}")
        if t < 0:
            raise ValueError(f"meeting {i}: time must not be negative")
        out.append({"index": i, "time": t, "workers": w, "place": pl})
    return sorted(out, key=lambda m: m["time"])
