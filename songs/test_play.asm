; Test chart for tests/test_play.py. Notes are far apart so each test can
; look at one of them. Frames are song frames (wSongFrame).

INCLUDE "song.inc"

    song_begin TestPlay, "TEST PLAY", 120, TestPlay_Audio, TestPlay_Chart, TestPlay_Sounds, 0, 1200

TestPlay_Audio:
    audio_header 0, 0, 0, 0

TestPlay_Chart:
    chart_note 120, PAD_B, 0
    chart_note 180, PAD_A, 1
    chart_note 240, PAD_SELECT, 2
    chart_note 300, PAD_START, 3
    chart_note 360, PAD_LEFT, SOUND_SILENT      ; LEFT+B: a Left tap and a B note
    chart_note 360, PAD_LEFT | PAD_B, 4
    chart_note 420, PAD_UP, 5                   ; D-pad tap
    chart_hold 480, 540, PAD_UP, 6
    chart_note 510, PAD_LEFT, 7                 ; tap inside the hold
    chart_note 510, PAD_UP | PAD_A, 8           ; button while Up is held
    chart_hold 600, 660, PAD_DOWN, 9
    chart_keysound 720, PAD_DOWN | PAD_A, 10
    chart_note 780, PAD_B, 11
    chart_note 840, PAD_B, 12                   ; B + A chord
    chart_note 840, PAD_A, 13
    chart_end 1000

TestPlay_Sounds:
    FOR N, 14
        sound CH_PULSE1, C_5 + N, 8, 2, $F3, 0
    ENDR
