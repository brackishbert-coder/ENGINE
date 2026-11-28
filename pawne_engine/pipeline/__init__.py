# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The whole film, wired together. Inputs: a song (whole or remixed), up to six structures (pictures or structure files), up to three
theme pictures, a folder of character reports. Steps:
   song     whole as given, or rearranged by the remixer (seeded)
   story    the structures are read for a story; the Mad Lib script fills from it (or from the default Pawn-E script)
   theme    the theme pictures give every scene a look
   bodies   each character's body is drawn, read back through the doodle interpreter, and rigged
   film     each scene is drawn with the doodle director: the place, the characters walking it
   sound    the characters' footsteps are notes on the map, heard from the middle of the place (distance, delay, stereo) over the song
   cast     after the film each character learns and chooses its own jobs; the reports are written back
    python -m pawne_engine.pipeline SONG --structures A B C ... --themes X Y Z --cast folder --mode whole|remix --seed N --out film.mp4
"""
from .story_film import make_story_film
