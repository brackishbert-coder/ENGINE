# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Dimensional experiments as an engine package: Life in any number of dimensions, the exact lift and lowering of a rule
from one dimension to the next, and the births turned into sound.

life.py    one step of Life in N dimensions (a box sum done one axis at a time, so N passes, not 3^N)
rules.py   born/stays ranges as exact fractions; up (stack three copies) and down (the same step backward)
sound.py   births on each side of each axis become notes through pawne_engine.music
Nothing here draws a picture; films from these worlds go through the doodle director.
"""
from .life import box_sum, step, seed, run, stack_copies
from .rules import CONWAY, up, down, rule_at, lifted, live_point_count
from .sound import births_by_axis, score_from_run
