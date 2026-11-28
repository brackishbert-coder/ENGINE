# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Turn a few ordinary files and one number into a film.

Audio (MP3 or WAV), diagram files (Markdown, text or JSON), pictures (BMP, JPEG, PNG) and a seed go in.
One MP4 comes out, drawn by whichever director is plugged in. Nothing is guessed about what the pictures show;
only what the files plainly say is used, and the report says what was left alone.
"""
from .inputs import Request, InputError, inventory
from .structure import build_structure
from .creative import plan_creative, build_director
from .sync import to_48k, find_beats, retime
from .produce import produce

__all__ = ["Request", "InputError", "inventory", "build_structure", "plan_creative", "build_director",
           "to_48k", "find_beats", "retime", "produce"]
