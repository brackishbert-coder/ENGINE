# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""How to plug in your own director.

A DIRECTOR is any object with two things:

    specs     a non-empty list of (spec, milliseconds) pairs, in time order
    render(spec, check=False)    returns a Pillow image for that spec

The MP4 engine samples the timeline at a constant frame rate, calls render() once for each
new spec, resizes the picture to the output size, and encodes it. It never looks inside a spec.
The Doodle Director (a separate package) meets this contract, and so can yours.

Optional attribute:
    time_offset_s   seconds from the start of the film until the simulation clock starts
                    (for example, an intro). Speech is placed after this offset. Default 0.

A TOWN DIRECTOR BUILDER turns a town simulation into a director:

    def build_town_director(town, sim, fps=10, credits=None, **options):
        ...
        return director

Register one by name, or hand one to make_film() directly:

    from pawne_engine.director.api import register_town_director
    register_town_director("mine", build_town_director)
    make_film("out.mp4", director="mine")

make_film also accepts a function, a path to a Python file that defines build_town_director, or
"package.module:function". Files and modules you name are run as code, so only use ones you trust.
"""
import importlib
import runpy
from pathlib import Path

_TOWN = {}


class DirectorError(TypeError):
    pass


def check_director(d):
    """Raise DirectorError, with a plain message, unless d meets the contract. Returns d."""
    specs = getattr(d, "specs", None)
    if not isinstance(specs, (list, tuple)) or not specs:
        raise DirectorError("a director needs a non-empty list called specs")
    for k, item in enumerate(specs):
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            raise DirectorError(f"specs[{k}] must be a (spec, milliseconds) pair")
        ms = item[1]
        if not isinstance(ms, (int, float)) or isinstance(ms, bool) or ms < 0:
            raise DirectorError(f"specs[{k}] has a bad duration: {ms!r}")
    if sum(ms for _, ms in specs) <= 0:
        raise DirectorError("the director's total duration must be positive")
    if not callable(getattr(d, "render", None)):
        raise DirectorError("a director needs a render(spec, check=False) method")
    return d


def register_town_director(name, builder):
    if not callable(builder): raise DirectorError("a builder must be callable")
    _TOWN[name] = builder


def town_director_names():
    return sorted(_TOWN)


def get_town_director(ref):
    """Find a builder from a name or trusted callable, script, or module.

    Scripts and modules execute with the same permissions as the engine; this
    extension mechanism is not a sandbox.
    """
    if callable(ref): return ref
    if not isinstance(ref, (str, Path)): raise DirectorError(f"cannot use {ref!r} as a director")
    ref = str(ref)
    if ref in _TOWN: return _TOWN[ref]
    if ref.endswith(".py"):
        p = Path(ref)
        if not p.is_file(): raise DirectorError(f"director script not found: {ref}")
        fn = runpy.run_path(str(p)).get("build_town_director")
        if not callable(fn): raise DirectorError("the script must define build_town_director(town, sim, ...)")
        return fn
    if ":" in ref:
        mod, _, attr = ref.partition(":")
        fn = getattr(importlib.import_module(mod), attr, None)
        if not callable(fn): raise DirectorError(f"{ref} is not a callable")
        return fn
    raise DirectorError(f"unknown director {ref!r}; registered: {', '.join(town_director_names()) or 'none'}")


def _register_defaults():
    """Register the Doodle Director if its package sits next to the engine. The engine works without it."""
    try:
        from doodle_director.town_adapter import build_town_director
    except ImportError:
        return
    register_town_director("doodle", build_town_director)


_register_defaults()
