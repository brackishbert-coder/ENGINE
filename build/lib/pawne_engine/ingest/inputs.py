# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Check the request and list every input with its fingerprint. Inputs are only ever read."""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from ..readers.formats import sniff, IMAGE_FORMATS, AUDIO_FORMATS

STRUCTURE_SUFFIXES = (".md", ".markdown", ".txt", ".graph", ".json")
MAX_SEED_DIGITS = 40


class InputError(ValueError):
    """A request problem, worded so the person who made it can fix it."""


@dataclass
class Request:
    output: str
    audio: str | None = None
    structures: tuple = ()
    art: tuple = ()
    seed: int = 1
    credits: tuple = ()
    fps: int = 12
    width: int = 720
    height: int = 480
    director: str = "doodle"
    toolkit: str = "doodle"
    credits_ms: int = 6000
    subtitles: bool = True
    motion_tolerance: float | None = 2.0
    extras: dict = field(default_factory=dict)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory(req: Request) -> dict:
    """Validate and fingerprint. Returns {'files': [...], 'seed', 'fingerprint'}."""
    if not isinstance(req.seed, int) or isinstance(req.seed, bool) or req.seed < 0 or len(str(req.seed)) > MAX_SEED_DIGITS:
        raise InputError("The seed must be a whole number, zero or more.")
    if req.width % 16 or req.height % 16 or req.width < 64 or req.height < 64:
        raise InputError("Width and height must be multiples of 16, at least 64.")
    if req.fps < 1 or req.fps > 60:
        raise InputError("Frames per second must be between 1 and 60.")
    files, seen = [], set()

    def take(role, path, allowed_check):
        p = Path(path)
        if not p.is_file():
            raise InputError(f"{role}: {path} is not a file.")
        rp = p.resolve()
        if rp in seen:
            raise InputError(f"{role}: {path} was given twice.")
        seen.add(rp)
        data = p.read_bytes()
        kind = allowed_check(p, data)
        files.append({"role": role, "slot": sum(1 for f in files if f["role"] == role) + 1,
                      "name": p.name, "path": str(p), "bytes": len(data), "format": kind, "sha256": _sha(data)})

    def audio_ok(p, data):
        kind = sniff(data)
        if kind not in AUDIO_FORMATS:
            raise InputError(f"audio: {p.name} is {kind or 'not a known format'}; give MP3 or WAV.")
        return kind

    def art_ok(p, data):
        kind = sniff(data)
        if kind not in IMAGE_FORMATS:
            raise InputError(f"art: {p.name} is {kind or 'not a known format'}; give BMP, JPEG or PNG.")
        return kind

    def structure_ok(p, data):
        if p.suffix.lower() not in STRUCTURE_SUFFIXES:
            raise InputError(f"structure: {p.name} should end in {', '.join(STRUCTURE_SUFFIXES)}.")
        try:
            data.decode("utf-8-sig")
        except UnicodeError:
            raise InputError(f"structure: {p.name} is not UTF-8 text.") from None
        return p.suffix.lower().lstrip(".")

    if req.audio:
        take("audio", req.audio, audio_ok)
    for s in req.structures:
        take("structure", s, structure_ok)
    for a in req.art:
        take("art", a, art_ok)
    if not files:
        raise InputError("Give at least one file: audio, a structure file, or a picture.")
    out = Path(req.output)
    if out.suffix.lower() != ".mp4":
        raise InputError("The output must end in .mp4.")
    if out.resolve() in seen:
        raise InputError("The output would overwrite an input.")
    if not out.parent.is_dir():
        raise InputError(f"The folder for the output does not exist: {out.parent}")
    h = hashlib.sha256()
    h.update(json.dumps([[f["role"], f["sha256"]] for f in files], sort_keys=True).encode())
    return {"files": files, "seed": req.seed, "fingerprint": h.hexdigest()}
