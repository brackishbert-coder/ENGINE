# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Choose who walks the town: names, speeds, colours and voices, from a small JSON file.

    {"agents": [
        {"name": "Moss", "speed": 110, "colour": [90, 220, 120], "voice": "alto"},
        {"name": "Pip",  "speed": 90,  "colour": [250, 180, 60],  "voice": {"base": "child", "rate": 1.2, "seed": 9}}
    ]}

A voice is a name from speech.VOICES, or an object with an optional "base" name and any Voice settings.
"""
import json
from dataclasses import fields

from ..speech import Voice
from ..speech.voices import voice as named_voice
from .sim import AgentSpec


class CastError(ValueError):
    pass


def _voice(spec, index):
    if spec is None:
        return Voice(seed=index + 1)
    if isinstance(spec, str):
        return named_voice(spec)
    if isinstance(spec, dict):
        spec = dict(spec)
        base = spec.pop("base", None)
        known = {f.name for f in fields(Voice)}
        bad = sorted(set(spec) - known)
        if bad:
            raise CastError(f"Unknown voice setting {bad[0]!r}. Settings: {', '.join(sorted(known))}.")
        return named_voice(base, **spec) if base else Voice(**{"seed": index + 1, **spec})
    raise CastError("A voice is a name or an object of settings.")


def load_cast(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    items = data.get("agents") if isinstance(data, dict) else None
    if not items or len(items) < 2:
        raise CastError("A cast needs an 'agents' list with at least two walkers.")
    names, out = set(), []
    for i, a in enumerate(items):
        name = a.get("name")
        if not isinstance(name, str) or not name.strip():
            raise CastError(f"Walker {i + 1} needs a name.")
        if name in names:
            raise CastError(f"The name {name!r} is used twice.")
        names.add(name)
        colour = tuple(int(c) for c in a.get("colour", (57, 255, 20)))
        if len(colour) != 3 or any(not 0 <= c <= 255 for c in colour):
            raise CastError(f"{name}: colour is three numbers from 0 to 255.")
        speed = float(a.get("speed", 100))
        if speed <= 0:
            raise CastError(f"{name}: speed must be above zero.")
        out.append(AgentSpec(name, speed, _voice(a.get("voice"), i), colour))
    return tuple(out)
