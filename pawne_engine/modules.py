# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Swappable pieces. The engine is a set of modules that plug together by name, and anyone can add or replace one without touching the engine.

kinds
  reader      picture path -> structure (the doodle interpreter is the built-in "doodle"; "json" reads a structure file)
  annotator   (picture path, structure) -> structure. Reads one more thing off the picture and adds it to the structure without removing anything:
              the place for an arrow reader (add "arrow": "forward" | "backward" | "both" to an edge) or a text reader (add "label": "..." to a node).
              Annotators run in the order they are named, after the reader.
  style       a remix style table (see remix/styles.py): a name and a dictionary of sixteen-step patterns
  director    a toolkit for drawing films (the doodle director is the built-in "doodle"); see director/toolkit.py, which also takes a .py path

Add a piece from your own trusted file and name the file on the command line (`--plugin my_pieces.py`); the file is executed with the same
permissions as the engine, then calls `register`:

    from pawne_engine.modules import register
    @register("annotator", "sizes")
    def sizes(picture, structure): ...

A heuristic, not a rule: readers and annotators lean toward generic methods (arithmetic on the picture) or data that does not come from any one person's
drawings, so each can be swapped without disturbing the rest. Nothing here enforces that; anyone can override it.
"""
from __future__ import annotations
import importlib.util, json
from pathlib import Path

KINDS = ("reader", "annotator", "style", "director")
_REG = {k: {} for k in KINDS}


def register(kind, name, obj=None):
    """register("reader", "mine", fn), or use as a decorator: @register("reader", "mine")."""
    if kind not in _REG:
        raise ValueError(f"unknown kind {kind!r}; the kinds are {', '.join(KINDS)}")
    def put(o):
        _REG[kind][name] = o
        if kind == "style":
            from .remix.styles import STYLES
            STYLES[name] = o
        return o
    return put if obj is None else put(obj)


def get(kind, name):
    _builtins()
    if kind not in _REG or name not in _REG[kind]:
        raise KeyError(f"no {kind} named {name!r}; available: {', '.join(names(kind)) or 'none'}")
    return _REG[kind][name]


def names(kind):
    _builtins()
    return sorted(_REG[kind])


def load_plugin(path):
    """Execute a trusted Python plugin once so its register() calls take effect.

    This is deliberately an extension hook, not a sandbox. A plugin has the
    same filesystem and process permissions as the engine.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"plugin file not found: {p}")
    spec = importlib.util.spec_from_file_location("pawne_plugin_" + p.stem, p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def read_structure(picture_or_structure, reader="doodle", annotators=()):
    """A structure dict from a dict, a .json file, or a picture (through the named reader), then through each named annotator in order."""
    item = picture_or_structure
    if isinstance(item, dict):
        s = item; picture = None
    else:
        p = Path(item); picture = str(p)
        s = get("reader", "json" if p.suffix.lower() == ".json" else reader)(picture)
    for a in annotators:
        fn = a if callable(a) else get("annotator", a)
        out = fn(picture, s)
        if not _preserves_structure(s, out):
            raise ValueError(f"annotator {getattr(fn, '__name__', a)} must add to the structure without changing or removing existing nodes or edges")
        s = out
    return s


def _contains(original, candidate):
    """True when candidate retains original exactly and only adds information."""
    if isinstance(original, dict):
        return isinstance(candidate, dict) and all(k in candidate and _contains(v, candidate[k]) for k, v in original.items())
    if isinstance(original, list):
        return isinstance(candidate, list) and len(candidate) == len(original) and all(_contains(a, b) for a, b in zip(original, candidate))
    return original == candidate


def _preserves_items(original, candidate):
    if not isinstance(candidate, list):
        return False
    remaining = list(candidate)
    for item in original:
        match = next((i for i, possible in enumerate(remaining) if _contains(item, possible)), None)
        if match is None:
            return False
        remaining.pop(match)
    return True


def _preserves_structure(original, candidate):
    return (isinstance(candidate, dict) and isinstance(original, dict)
            and "nodes" in candidate and "edges" in candidate
            and _preserves_items(original.get("nodes", []), candidate["nodes"])
            and _preserves_items(original.get("edges", []), candidate["edges"])
            and all(k in candidate and _contains(v, candidate[k])
                    for k, v in original.items() if k not in ("nodes", "edges")))


_done = []


def _builtins():
    if _done:
        return
    _done.append(1)
    def doodle(path):
        from .doodle_reader import read_doodle, interpret_to_structure
        return interpret_to_structure(read_doodle(str(path)), Path(path).stem)
    _REG["reader"].setdefault("doodle", doodle)
    _REG["reader"].setdefault("json", lambda path: json.loads(Path(path).read_text()))
    from .remix.styles import STYLES
    for k, v in STYLES.items():
        _REG["style"].setdefault(k, v)
    _REG["director"].setdefault("doodle", "doodle")
