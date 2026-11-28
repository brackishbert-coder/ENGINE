# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A character's report is a plain text file. Lines are `key: value`; history lines start with `- film N:`.
Open it, change a line, and the next film follows it: the file is the only copy."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CAST = {                   # name: starting jobs (only starting: any job can be dropped or added)
    "#io+": ["draw"],
    "#io-": ["ask"],
    "#ONE": ["observe", "listen"],
    "#ZRO": ["follow"],
    "#TRASH": ["inspect", "consume"],
}
JOB_POOL = ["draw", "ask", "observe", "listen", "follow", "inspect", "consume", "carry", "walk", "sing", "build", "wait"]


@dataclass
class Report:
    name: str
    films: int = 0
    jobs: list = field(default_factory=list)
    liking: dict = field(default_factory=dict)       # job -> whole number: how well it has gone
    met: list = field(default_factory=list)
    places: list = field(default_factory=list)
    carried: list = field(default_factory=list)      # short notes the character takes into the next film
    history: list = field(default_factory=list)      # lines like "film 2: picked up listen (saw #ONE do it)"


def new_report(name, jobs=None):
    if jobs is None:
        jobs = DEFAULT_CAST.get(name, [])
    return Report(name=name, jobs=list(jobs), liking={j: 0 for j in jobs},
                  history=[f"film 0: started with {', '.join(jobs) if jobs else 'no jobs'}"])


def _join(xs):
    return ", ".join(xs)


def write_report(r: Report, path):
    lines = ["HIGH-LEVEL, OUT-OF-SYSTEM WORK", f"character: {r.name}", f"films: {r.films}", f"jobs: {_join(r.jobs)}",
             f"liking: {_join(f'{j} {v}' for j, v in r.liking.items())}", f"met: {_join(r.met)}",
             f"places: {_join(r.places)}", f"carried: {' | '.join(r.carried)}", "history:"]
    lines += [f"- {h}" for h in r.history]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _split(v, sep=","):
    return [x.strip() for x in v.split(sep) if x.strip()]


def read_report(path) -> Report:
    r, in_history, seen = Report(name=""), False, set()
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line or line.startswith("HIGH-LEVEL"):
            continue
        if in_history and line.startswith("- "):
            r.history.append(line[2:]); continue
        if ":" not in line:
            raise ValueError(f"cannot read this line of {path}: {line!r}")
        k, v = line.split(":", 1); k, v = k.strip(), v.strip(); seen.add(k)
        if k == "character": r.name = v
        elif k == "films": r.films = int(v)
        elif k == "jobs": r.jobs = _split(v)
        elif k == "liking":
            for part in _split(v):
                j, n = part.rsplit(" ", 1); r.liking[j] = int(n)
        elif k == "met": r.met = _split(v)
        elif k == "places": r.places = _split(v)
        elif k == "carried": r.carried = _split(v, "|")
        elif k == "history": in_history = True
        else: raise ValueError(f"unknown line {k!r} in {path}")
    if not r.name:
        raise ValueError(f"{path} has no character line")
    return r


def save_cast(cast: dict, folder):
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    for name, r in cast.items():
        write_report(r, folder / (name.replace("#", "hash_").replace("+", "plus").replace("-", "minus") + ".txt"))


def load_cast(folder, defaults=True) -> dict:
    """Read every report in a folder. Missing default characters start fresh (with empty learning)."""
    folder = Path(folder); cast = {}
    if folder.exists():
        for p in sorted(folder.glob("*.txt")):
            r = read_report(p); cast[r.name] = r
    if defaults:
        for name in DEFAULT_CAST:
            cast.setdefault(name, new_report(name))
    return cast
