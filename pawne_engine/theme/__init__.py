# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The theme pictures. Up to three pictures are not drawn in the film; they change what the film is like. Each picture is read
into separate dials (never one combined score): its colours, how bright, how warm, how busy, how turbulent, which way it leans,
how symmetric. Then the dials are carried across the film's scenes, picture one to picture two to picture three, and every scene
gets a look: its colours, how fast it cuts, which way and how swirly things move, how bright the world is.

reader.py   a picture into dials
apply.py    dials carried across a script's scenes
"""
from .reader import read_theme, DIALS
from .apply import apply_theme
