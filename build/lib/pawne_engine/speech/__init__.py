# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""In-house speech: text to phonemes to a formant synthesiser. No external speech program."""
from .synth import Voice, say, say_phonemes, SAMPLE_RATE
from .phonemes import text_to_phonemes
from .voices import VOICES, voice, with_settings

__all__ = ["Voice", "say", "say_phonemes", "SAMPLE_RATE", "text_to_phonemes", "VOICES", "voice", "with_settings"]
