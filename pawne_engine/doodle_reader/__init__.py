# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The doodle interpreter. A photograph or scan of a drawing goes in; a structure comes out: places, links, containment
and written marks, as the JSON the film maker already takes. No language model and no training: only arithmetic on pixels.

Reading a doodle like a map:
  places        closed shapes (a region of paper with ink all round it)
  links         two places that share a wall
  containment   a place whose only neighbour is another place sits inside it
  writing       small marks in a row, grouped into letters, words and lines (read as letters only if asked)
Colours are named from the ink. Nothing is guessed about what a shape means; the structure says only what is there.
"""
from .reader import read_doodle, interpret_to_structure, DEFAULTS
