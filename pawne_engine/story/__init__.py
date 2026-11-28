# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The story. A reader finds the story in the structures (cycles, branches, hubs, tangles); a template, a Mad Lib with blanks
for characters, places and song sections, fills itself from that story, or from a default Pawn-E script when none is found.
Anything can also be filled by hand. The result is a script (scenes with times, places, who does what) that the film reads,
and events that each character learns from (see pawne_engine.cast).

reader.py     motifs in each structure and whether a story is present
template.py   the skeleton, the blanks, filling them, and the events for the cast
"""
from .reader import read_story, page_motif, MOTIFS
from .template import make_script, script_events, JOB_MOTIF
