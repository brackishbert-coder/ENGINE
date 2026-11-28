# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A small town you can simulate: a road map, walkers who pick places and talk when they meet."""
from .layout import Town, load_town
from .sim import AgentSpec, Simulation, simulate, mix_audio
from .render import FrameRenderer

__all__ = ["Town", "load_town", "AgentSpec", "Simulation", "simulate", "mix_audio", "FrameRenderer"]
