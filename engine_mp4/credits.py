"""End-card credit policy; independent of seed interpretation and file paths."""
from __future__ import annotations

DEFAULT_CREDITS = (
    "Created by the author",
    "AI Creative Collaborator: Sparkle GPT",
    "Guardian of the translation: Commander Carrot",
)

def credit_lines(additional=()):
    if isinstance(additional, str):
        raise TypeError("additional credits must be a sequence of strings")
    extras = []
    for name in additional:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("credit must contain a name")
        if any(ch in name for ch in "\r\n\x00"):
            raise ValueError("credit must be a single line")
        extras.append(name.strip())
    return list(DEFAULT_CREDITS) + extras

def append_credits(director, additional=(), duration_ms=11000):
    """Append end-card to an existing Doodle Director timeline, without changing shots."""
    if not hasattr(director, 'card'):
        raise TypeError("director must support card(lines, ms)")
    lines = credit_lines(additional)
    director.card(lines, duration_ms)
    return director
