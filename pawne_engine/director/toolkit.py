# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Drawing toolkits: the pen classes a piece uses to lay out a scene. Pluggable, like town directors.

A TOOLKIT is any module or object that provides:

    colours   INK DIM GHOST YELLOW WARM CYAN             (r, g, b) tuples
    marks     Stroke(name, points, colour, width, seed, wobble=, step=)   a pen stroke
              Label(name, (x, y), text, colour, size, anchor=)             handwriting
    helpers   cost(items) -> pen budget of a list of marks;  pen_width(width, t, i, phase)
    Director  Director(title, subtitle=None, seed=1, ms=80) with
                  group(name, items, layer="ink" or "sticky")   total(name)
                  draw(name, frames, caption=, head=)   hold(ms, caption=)   card(lines, ms)
                  push(ms)    state["reveal"][name]   state["caption"]
                  specs  (list of (spec, ms))   render(spec, check=False) -> Pillow image
                  frames(check=True) -> [(image, ms)]    problems

The Doodle Director package is the default ("doodle"). Register your own with register_toolkit, or pass a module,
a path to a .py file, or "package.module" to anything that takes a toolkit. Named files and modules are run as code.
"""
import importlib
import runpy
from pathlib import Path

REQUIRED = ("INK", "DIM", "GHOST", "YELLOW", "WARM", "CYAN", "Stroke", "Label", "cost", "pen_width", "Director")
DIRECTOR_METHODS = ("group", "total", "draw", "hold", "card", "push", "render", "frames")
_TOOLKITS = {}


class ToolkitError(TypeError):
    pass


def check_toolkit(tk):
    missing = [n for n in REQUIRED if not hasattr(tk, n)]
    if missing:
        raise ToolkitError("a toolkit is missing: " + ", ".join(missing))
    lacking = [m for m in DIRECTOR_METHODS if not callable(getattr(tk.Director, m, None))]
    if lacking:
        raise ToolkitError("the toolkit's Director is missing methods: " + ", ".join(lacking))
    return tk


def register_toolkit(name, toolkit):
    _TOOLKITS[name] = check_toolkit(toolkit)


def toolkit_names():
    return sorted(set(_TOOLKITS) | ({"doodle"} if _doodle_available() else set()))


def _doodle_available():
    try:
        importlib.import_module("doodle_director.doodle_director")
        return True
    except ImportError:
        return False


def get_toolkit(ref="doodle"):
    """Find a toolkit from a name or trusted Python object, file, or module.

    Python files and modules execute with the same permissions as the engine;
    this extension mechanism is not a sandbox.
    """
    if not isinstance(ref, (str, Path)):
        return check_toolkit(ref)
    ref = str(ref)
    if ref in _TOOLKITS:
        return _TOOLKITS[ref]
    if ref == "doodle":
        try:
            return check_toolkit(importlib.import_module("doodle_director.doodle_director"))
        except ImportError as exc:
            raise ToolkitError("the Doodle Director package is not installed next to the engine; "
                               "pass your own toolkit") from exc
    if ref.endswith(".py"):
        p = Path(ref)
        if not p.is_file():
            raise ToolkitError(f"toolkit script not found: {ref}")
        import types
        mod = types.SimpleNamespace(**runpy.run_path(str(p)))
        return check_toolkit(mod)
    try:
        return check_toolkit(importlib.import_module(ref))
    except ImportError as exc:
        raise ToolkitError(f"unknown toolkit {ref!r}; registered: {', '.join(toolkit_names()) or 'none'}") from exc
