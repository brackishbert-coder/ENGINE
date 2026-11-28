# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The Doodle Director: pen-stroke animator. A separate package from the engine; the engine only knows
the contract in pawne_engine.director.api. Importing this package registers it as "doodle"."""
from .doodle_director import *  # noqa: F401,F403
from .doodle_director import Director, Stroke, Line, Fill, Label  # noqa: F401
from .town_adapter import build_town_director  # noqa: F401
