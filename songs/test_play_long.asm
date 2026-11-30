; Test chart for tests/test_play.py: Left/Right long notes, a combo note with
; two directions, then B notes every 30 frames to miss (auto-pause).

INCLUDE "song.inc"

    song_begin TestPlayLong, "TEST PLAY LONG", 120, TestPlayLong_Audio, TestPlayLong_Chart, TestPlayLong_Sounds, 0, 2400

TestPlayLong_Audio:
    audio_header 0, 0, 0, 0

TestPlayLong_Chart:
    chart_hold 60, 120, PAD_LEFT, 0
    chart_hold 180, 240, PAD_RIGHT, 1
    chart_note 300, PAD_UP | PAD_LEFT, SOUND_SILENT ; UP+LEFT+A: a diagonal tap
    chart_note 300, PAD_UP | PAD_LEFT | PAD_A, 2    ; and an A note
    FOR N, 46
        chart_note 420 + N * 30, PAD_B, 3
    ENDR
    chart_end 1860

TestPlayLong_Sounds:
    FOR N, 4
        sound CH_PULSE1, C_5 + N, 8, 2, $F3, 0
    ENDR
