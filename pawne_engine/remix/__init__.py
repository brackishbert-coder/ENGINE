# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The remixer. A recorded song goes in; the same song comes out whole, or rearranged on its own bars.

analysis.py   steady beat grid (tempo, then beats, then bars) and sections, from the sound alone
plan.py       a seeded set of rules that turns the bars and sections into an arrangement (a list of steps you can read)
render.py     cuts the bars out of the recording, plays them in the planned order, joins them without clicks

Whole or remixed is a command line choice:
    python -m pawne_engine.remix song.wav --mode whole  --out out.wav
    python -m pawne_engine.remix song.wav --mode remix --seed 3 --out out.wav
Three modes: whole, remix, and both (the original played all the way through, then the remix). A style (python -m pawne_engine.remix --list-styles)
lays electronic drums and treatment over the remix: --style heavy-beats, house, techno, breakbeat, drum-and-bass, dubstep, trance, lofi, ambient.
The recording's own sound is always used; nothing here makes new notes (that is pawne_engine.music).
"""
from .analysis import analyse
from .plan import make_plan
from .render import render_plan, remix_file, arrange
from .styles import STYLES, list_styles, apply_style
