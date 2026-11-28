# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Ready-made voices. Pick one by name, or start from one and change a setting with with_settings()."""
from dataclasses import replace

from .synth import Voice

VOICES = {
    "narrator": Voice(f0=105, rate=0.95, tract=1.0, seed=11, intonation=1.0),
    "bass": Voice(f0=78, rate=0.9, tract=1.18, seed=12, breath=0.05),
    "baritone": Voice(f0=95, rate=1.0, tract=1.08, seed=13),
    "tenor": Voice(f0=135, rate=1.05, tract=0.97, seed=14),
    "alto": Voice(f0=185, rate=1.0, tract=0.9, seed=15),
    "soprano": Voice(f0=240, rate=1.0, tract=0.84, seed=16),
    "child": Voice(f0=290, rate=1.15, tract=0.72, seed=17, intonation=1.4),
    "elder": Voice(f0=100, rate=0.8, tract=1.05, seed=18, jitter=0.02, breath=0.07, intonation=0.8),
    "whisper": Voice(f0=120, rate=0.95, tract=1.0, seed=19, whisper=1.0, volume=0.5),
    "robot": Voice(f0=110, rate=1.0, tract=1.0, seed=20, jitter=0.0, intonation=0.0, breath=0.0),
}


def voice(name: str, **changes) -> Voice:
    """A named voice, optionally with settings changed: voice('alto', rate=1.2)."""
    if name not in VOICES:
        raise KeyError(f"No voice named {name!r}. Choose from: {', '.join(sorted(VOICES))}.")
    return replace(VOICES[name], **changes)


def with_settings(v: Voice, **changes) -> Voice:
    return replace(v, **changes)
