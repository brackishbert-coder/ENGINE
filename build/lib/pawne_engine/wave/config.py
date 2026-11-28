"""Config: every input the engine takes, with defaults and validation.

A config is a JSON object. Keys you leave out take the defaults below.
Unknown keys are an error, so a typo never passes silently.
"""
import json
from dataclasses import dataclass, field, asdict, fields


@dataclass
class Config:
    # ---- text on the sheet ------------------------------------------------
    title: str = "Wave engine"
    subtitle: str = "five dimensions, seen two at a time"
    scene_seed: int = 1116            # pen tremor seed

    # ---- the wave (mathematics) -------------------------------------------
    dims: int = 5                     # D: dimensions of the displacement
    modes: list = field(default_factory=lambda: [1, 2, 3, 4, 5])        # standing-wave number per dimension
    freqs_hz: list = field(default_factory=lambda: [0.55, 0.80, 1.05, 1.30, 1.70])  # natural phase speed per dimension
    amps: list = field(default_factory=lambda: [1.0, 0.85, 0.7, 0.55, 0.45])         # amplitude per dimension
    coupling: float = 0.9             # Kuramoto coupling between ring neighbours (rad/s)
    points: int = 121                 # samples along the string
    projection_seed: int = 54         # seed for the starting 2-D view of the D-space
    base_spin: float = 0.55           # rad/s the view turns with an empty ratchet
    wall_gain: float = 2.2            # height scale before the wall test (walls sit at 1)

    # ---- the ratchet ------------------------------------------------------
    bpm: float = 140.0
    act_seconds: float = 8.0
    capacities: list = field(default_factory=lambda: [5, 6, 7, 8])     # ratchet size per act (cycled)
    two_teeth_severity: float = 2.2   # crest speed (heights per second) above which a hit moves two teeth
    release_beats: float = 4.0        # after a release, hits do not charge for this many beats
    refractory_s: float = 0.44        # minimum time between hits, minus 0.17 * charge

    # ---- time ---------------------------------------------------------------
    seconds: float = 32.0             # length of the simulated piece
    sim_hz: int = 120                 # simulation steps per second
    frame_ms: int = 100               # GIF frame delay during the piece (multiple of 10)
    intro_draw_frames: int = 24       # frames the pen takes to draw the first string
    intro_hold_ms: int = 1500
    credits_ms: int = 3600

    # ---- sound ----------------------------------------------------------------
    sample_rate: int = 44100
    mp4_fps: int = 12                 # pictures per second in the MP4 file
    roots_hz: list = field(default_factory=lambda: [146.83, 155.56, 130.81, 138.59])  # chord root per release cycle
    ratios: list = field(default_factory=lambda: [1.0, 1.25, 1.5, 1.875, 2.25])         # voice interval per dimension
    glide_hz: float = 54.0            # where the release glide starts
    voice_level: float = 0.55
    strike_level: float = 0.35
    glide_level: float = 0.6

    # ---- output ---------------------------------------------------------------
    out_dir: str = "out"
    basename: str = "wave_engine"
    make_mp4: bool = True

    # -------------------------------------------------------------------------
    def validate(self):
        D = self.dims
        assert D >= 2, "dims must be at least 2"
        for k in ("modes", "freqs_hz", "amps", "ratios"):
            assert len(getattr(self, k)) == D, f"{k} needs exactly dims={D} entries"
        assert all(a > 0 for a in self.amps), "amps must be positive"
        assert self.capacities and all(int(c) >= 1 for c in self.capacities), "capacities must be >= 1"
        assert self.frame_ms % 10 == 0 and self.frame_ms >= 20, "frame_ms must be a multiple of 10, at least 20"
        assert self.sim_hz * self.frame_ms % 1000 == 0, "sim_hz * frame_ms must be a whole number of steps"
        assert self.seconds > 0 and self.bpm > 0 and self.act_seconds > 0
        assert self.points >= 16
        assert self.roots_hz, "roots_hz needs at least one root"
        assert len(self.title) <= 26, "title must fit the title zone (26 characters)"
        return self

    @property
    def beat(self):
        return 60.0 / self.bpm

    @property
    def bar(self):
        return 4 * self.beat

    def to_dict(self):
        return asdict(self)


def load(path=None, overrides=None):
    data = {}
    if path:
        with open(path) as f:
            data = json.load(f)
    if overrides:
        data.update(overrides)
    known = {f.name for f in fields(Config)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"unknown config keys: {unknown}")
    return Config(**data).validate()
