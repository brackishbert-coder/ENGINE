# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""End-card credits. Empty by default: whoever makes a film supplies their own lines."""
from __future__ import annotations

DEFAULT_CREDITS = ()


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
    """Append an end card to a director that has card(lines, ms). Does nothing when there are no lines."""
    if not hasattr(director, "card"):
        raise TypeError("director must support card(lines, ms)")
    lines = credit_lines(additional)
    if lines:
        director.card(lines, duration_ms)
    return director
