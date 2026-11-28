# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Read arrows out of diagram files, and nothing else.

Only plain 'a -> b -> c' lines and JSON with nodes and edges count. Anything else that looks like it might
mean something is listed as left alone. Pictures give their size only; their contents are not interpreted.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

from ..readers.formats import read_image

MAX_NODES, MAX_EDGES = 12000, 24000
IDENT = r"[A-Za-z_][A-Za-z0-9_.:-]{0,79}"
CHAIN = re.compile(r"^\s*(?:[-*+]\s+)?(?:\d+[.)]\s+)?(" + IDENT + r"(?:\s*(?:->|→)\s*" + IDENT + r")+)\s*$")
TOKEN = re.compile(IDENT)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def build_structure(manifest: dict) -> dict:
    nodes, edges, left_alone, issues, keys = {}, [], [], [], set()

    def node(label, src, where):
        if not isinstance(label, str) or not re.fullmatch(IDENT, label):
            issues.append({"source": src, "problem": f"unsupported label {label!r}"})
            return None
        k = f"{src}:{label}"
        if k not in nodes:
            if len(nodes) >= MAX_NODES:
                raise ValueError("too many nodes")
            nodes[k] = {"id": k, "label": label, "source": src, "first_seen": where}
        return k

    def edge(a, b, src, where):
        x, y = node(a, src, where), node(b, src, where)
        if x is None or y is None:
            return
        key = (x, y, json.dumps(where, sort_keys=True))
        if key in keys:
            return
        if len(edges) >= MAX_EDGES:
            raise ValueError("too many edges")
        keys.add(key)
        edges.append({"from": x, "to": y, "source": src, "at": where, "self_loop": x == y})

    def lines(text, src):
        fence = None
        for n, line in enumerate(text.splitlines(), 1):
            m = FENCE.match(line)
            if m:
                fence = m.group(1)[0] if fence is None else (None if fence == m.group(1)[0] else fence)
                continue
            if fence:
                continue
            m = CHAIN.fullmatch(line)
            if m:
                t = TOKEN.findall(m.group(1))
                for a, b in zip(t, t[1:]):
                    edge(a, b, src, {"line": n})
            elif "->" in line or "→" in line:
                left_alone.append({"source": src, "line": n, "text": line[:200]})

    def json_graph(data, src):
        if not isinstance(data, dict) or not isinstance(data.get("nodes", []), list) or not isinstance(data.get("edges", []), list):
            issues.append({"source": src, "problem": "JSON needs an object with nodes and edges lists"})
            return
        for i, it in enumerate(data.get("nodes", [])):
            lab = it if isinstance(it, str) else it.get("id") if isinstance(it, dict) else None
            if lab is None:
                issues.append({"source": src, "problem": f"nodes[{i}] has no id"})
            else:
                node(lab, src, {"path": f"nodes[{i}]"})
        for i, it in enumerate(data.get("edges", [])):
            if not isinstance(it, dict) or not isinstance(it.get("from"), str) or not isinstance(it.get("to"), str):
                issues.append({"source": src, "problem": f"edges[{i}] needs text from and to"})
                continue
            edge(it["from"], it["to"], src, {"path": f"edges[{i}]"})

    pictures = []
    for f in manifest["files"]:
        src = f"{f['role']}:{f['slot']}"
        if f["role"] == "structure":
            text = Path(f["path"]).read_text(encoding="utf-8-sig")
            if f["format"] == "json":
                try:
                    json_graph(json.loads(text), src)
                except json.JSONDecodeError as exc:
                    issues.append({"source": src, "problem": f"not valid JSON: {exc}"})
            else:
                lines(text, src)
        elif f["role"] == "art":
            w, h = read_image(f["path"]).size
            pictures.append({"source": src, "width": w, "height": h})
    return {"nodes": list(nodes.values()), "edges": edges, "pictures": pictures,
            "left_alone": left_alone, "issues": issues}
