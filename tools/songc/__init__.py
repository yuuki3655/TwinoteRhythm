"""songc: the song compiler. A score is a Python script that builds a Song.

    from songc import *
    song = Song(name="FirstSteps", title="FIRST STEPS", bpm=120)
    ...

Compile: PYTHONPATH=tools python -m songc songs/first_steps.py -o build/songs/first_steps.asm
See tools/songc/README.md.
"""
from .chart import parse_combo
from .errors import ChartError, ChartWarning, SongError, SongWarning
from .instruments import (SILENT, STANDARD_KIT, WAVE_SAW, WAVE_SINE, WAVE_SQUARE, WAVE_TRIANGLE,
                          Drum, Noise, Pulse, Sound, Wave)
from .song import Song
from .timing import FPS, Clock

__all__ = ["Song", "Pulse", "Wave", "Noise", "Drum", "Sound", "SILENT", "STANDARD_KIT",
           "WAVE_TRIANGLE", "WAVE_SAW", "WAVE_SQUARE", "WAVE_SINE",
           "SongError", "SongWarning", "ChartError", "ChartWarning", "Clock", "FPS", "parse_combo"]
