; Test song for tests/test_play.py: no notes (so no auto-pause), ends at 700.

INCLUDE "song.inc"

    song_begin TestPlayEnd, "TEST PLAY END", 120, TestPlayEnd_Audio, TestPlayEnd_Chart, TestPlayEnd_Sounds, 0, 700

TestPlayEnd_Audio:
    audio_header 0, 0, 0, 0

TestPlayEnd_Chart:
    chart_end 600

TestPlayEnd_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
