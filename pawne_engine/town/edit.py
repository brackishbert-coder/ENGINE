# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Edit a town file without touching JSON by hand.

    python3 -m pawne_engine.town.edit my_town.json new "Pebble Cove" 2000 1500
    python3 -m pawne_engine.town.edit my_town.json add-place "Bakery" shop 560 820
    python3 -m pawne_engine.town.edit my_town.json move-place "Bakery" 600 800
    python3 -m pawne_engine.town.edit my_town.json add-road 0 0 360 420 560 300
    python3 -m pawne_engine.town.edit my_town.json check
    python3 -m pawne_engine.town.edit my_town.json preview picture.png

Every change is checked before it is saved; a change that would break the town is refused and the file is left alone.
"""
from __future__ import annotations
import argparse
import copy
import json
import sys
from pathlib import Path

from .layout import Town, KINDS


class TownEditError(ValueError):
    """The change was refused; the message says why in plain words."""


def blank_town(name: str, width: int, height: int) -> dict:
    if width < 400 or height < 400:
        raise TownEditError("A town needs to be at least 400 by 400.")
    xs = [round(width * 0.25), round(width * 0.75)]
    ys = [round(height * 0.3), round(height * 0.7)]
    return {"name": name, "width": width, "height": height, "grid": {"xs": xs, "ys": ys},
            "chains": [], "land": [], "water": [], "places": []}


def check_town(spec: dict) -> list:
    """Return a list of problems in plain words; empty means the town is good to simulate."""
    problems = []
    try:
        town = Town(copy.deepcopy(spec))
    except Exception as exc:
        return [f"The town cannot be built: {exc}"]
    names = [p["name"] for p in town.places]
    for n in sorted({n for n in names if names.count(n) > 1}):
        problems.append(f"Two places are both called {n!r}.")
    for p in town.places:
        if not (0 <= p["x"] <= town.width and 0 <= p["y"] <= town.height):
            problems.append(f"{p['name']!r} is outside the map.")
    if len(town.places) < 2:
        problems.append("A town needs at least two places for anyone to walk between.")
    elif not problems:
        a = town.places[0]["door"]
        for p in town.places[1:]:
            try:
                town.path(a, p["door"])
            except ValueError:
                problems.append(f"No road leads from {town.places[0]['name']!r} to {p['name']!r}.")
    return problems


class TownEditor:
    """Holds a town as data. Each method changes it only if the result still checks out."""

    def __init__(self, spec: dict):
        self.spec = copy.deepcopy(spec)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.spec, f, indent=2, ensure_ascii=False)
            f.write("\n")

    def _find(self, name):
        for i, p in enumerate(self.spec["places"]):
            if p["name"] == name:
                return i
        raise TownEditError(f"There is no place called {name!r}. Places: {', '.join(p['name'] for p in self.spec['places']) or 'none'}.")

    def _try(self, change):
        before = copy.deepcopy(self.spec)
        change()
        try:
            Town(copy.deepcopy(self.spec))
        except Exception as exc:
            self.spec = before
            raise TownEditError(f"That change would break the town: {exc}") from None

    def add_place(self, name, kind, x, y):
        if kind not in KINDS:
            raise TownEditError(f"A place kind is one of {', '.join(KINDS)}; not {kind!r}.")
        if any(p["name"] == name for p in self.spec["places"]):
            raise TownEditError(f"There is already a place called {name!r}.")
        self._try(lambda: self.spec["places"].append({"name": name, "kind": kind, "x": x, "y": y}))

    def move_place(self, name, x, y):
        i = self._find(name)
        def go():
            self.spec["places"][i]["x"], self.spec["places"][i]["y"] = x, y
        self._try(go)

    def remove_place(self, name):
        i = self._find(name)
        self._try(lambda: self.spec["places"].pop(i))

    def rename_place(self, old, new):
        i = self._find(old)
        if any(p["name"] == new for p in self.spec["places"]):
            raise TownEditError(f"There is already a place called {new!r}.")
        self.spec["places"][i]["name"] = new

    def add_road(self, i, j, points):
        xs, ys = self.spec["grid"]["xs"], self.spec["grid"]["ys"]
        if not (0 <= i < len(xs) and 0 <= j < len(ys)):
            raise TownEditError(f"The junction ({i}, {j}) is not on the grid; columns 0-{len(xs) - 1}, rows 0-{len(ys) - 1}.")
        if not points:
            raise TownEditError("A road needs at least one point.")
        self._try(lambda: self.spec["chains"].append({"from": [i, j], "points": [list(p) for p in points]}))

    def add_land(self, points):
        if len(points) < 3:
            raise TownEditError("Land needs at least three points.")
        self.spec["land"].append([list(p) for p in points])

    def add_water(self, points):
        if len(points) < 2:
            raise TownEditError("Water needs at least two points.")
        self.spec["water"].append([list(p) for p in points])

    def describe(self):
        s = self.spec
        lines = [f"{s['name']}  {s['width']} x {s['height']}  grid {len(s['grid']['xs'])} x {len(s['grid']['ys'])}  "
                 f"extra roads {len(s['chains'])}  land {len(s['land'])}  water {len(s['water'])}"]
        lines += [f"  {p['kind']:<7} {p['name']}  ({p['x']}, {p['y']})" for p in s["places"]]
        return "\n".join(lines)


def _pairs(nums):
    if len(nums) % 2:
        raise TownEditError("Points come in pairs of numbers: x y x y ...")
    return [(nums[k], nums[k + 1]) for k in range(0, len(nums), 2)]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pawne_engine.town.edit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("command", choices=["new", "show", "check", "add-place", "move-place", "remove-place", "rename-place",
                                        "add-road", "add-land", "add-water", "preview"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    path = Path(a.file)
    try:
        if a.command == "new":
            if path.exists():
                raise TownEditError(f"{path} already exists; choose a new file name.")
            if len(a.args) != 3:
                raise TownEditError("Usage: new NAME WIDTH HEIGHT")
            ed = TownEditor(blank_town(a.args[0], int(a.args[1]), int(a.args[2])))
            ed.save(path)
            print(f"made {path}")
            return 0
        ed = TownEditor.load(path)
        k = a.args
        if a.command == "show":
            print(ed.describe())
        elif a.command == "check":
            problems = check_town(ed.spec)
            print("\n".join(problems) if problems else "The town is good to simulate.")
            return 1 if problems else 0
        elif a.command == "preview":
            if len(k) != 1:
                raise TownEditError("Usage: preview OUT.png")
            im = Town(copy.deepcopy(ed.spec)).static_map()
            im.resize((im.width // 2, im.height // 2)).save(k[0])
            print(f"wrote {k[0]}")
        else:
            if a.command == "add-place":
                ed.add_place(k[0], k[1], float(k[2]), float(k[3]))
            elif a.command == "move-place":
                ed.move_place(k[0], float(k[1]), float(k[2]))
            elif a.command == "remove-place":
                ed.remove_place(k[0])
            elif a.command == "rename-place":
                ed.rename_place(k[0], k[1])
            elif a.command == "add-road":
                ed.add_road(int(k[0]), int(k[1]), _pairs([float(v) for v in k[2:]]))
            elif a.command == "add-land":
                ed.add_land(_pairs([float(v) for v in k]))
            elif a.command == "add-water":
                ed.add_water(_pairs([float(v) for v in k]))
            ed.save(path)
            print(f"saved {path}")
    except (TownEditError, IndexError, ValueError) as exc:
        print(f"Not done: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
