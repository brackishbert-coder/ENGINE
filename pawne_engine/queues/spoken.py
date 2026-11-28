# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The story's marks as words, for a bubble to show and a voice to say.

The story is written with pictures as well as letters, and neither the handwriting font nor the speech
synthesiser has anything to draw or say for a picture. Each one becomes its own plain words, so a line
reads the same on screen as it sounds. The words for the eight the original simulator already spoke are
its own (sim2.py's table); the rest follow the same plain naming.
"""
from __future__ import annotations

import re

WORDS = {
    "\U0001FAE6": "lips",
    "❤": "red heart",
    "\U0001F9E1": "orange heart",
    "\U0001F992": "giraffe",
    "\U0001F44B": "waving hand",
    "\U0001F4AD": "thought bubble",
    "\U0001F634": "sleeping face",
    "\U0001F6CC": "bed",
    "\U0001F4E1": "satellite dish",
    "\U0001F47D": "alien",
    "\U0001F441": "eye",
    "\U0001F4BB": "laptop",
    "🌎": "earth",
    "∞": "infinity",
    "∴": "therefore",
    "₀": "nought", "₁": "one", "₂": "two", "ₙ": "n",
}
VARIATION = "️"


def as_words(text):
    """A line of the story with every picture replaced by its words. Letters and operators are left alone."""
    if not text:
        return ""
    out = text.replace(VARIATION, "")
    for mark, word in WORDS.items():
        if mark in out:
            out = out.replace(mark, " %s " % word)
    return re.sub(r"\s+", " ", out).strip()


def unspeakable(text):
    """Anything still left that is neither a letter, a digit, punctuation nor a space: what has no words yet."""
    return sorted({c for c in (text or "") if ord(c) > 0x2000 and c != VARIATION})
