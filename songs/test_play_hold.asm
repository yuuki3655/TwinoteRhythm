; Test chart for tests/test_play_hold.py: forgiving long notes (release
; window, dropouts, the hold direction counted as held or not near the end,
; and at the head: a button pressed just before the direction).
; Each part is far from the others so a test can play one part.

INCLUDE "song.inc"

    song_begin TestPlayHold, "TEST PLAY HOLD", 120, TestPlayHold_Audio, TestPlayHold_Chart, TestPlayHold_Sounds, 0, 1100

TestPlayHold_Audio:
    audio_header 0, 0, 0, 0

TestPlayHold_Chart:
    chart_hold 60, 120, PAD_UP, 0
    chart_note 120, PAD_B, 1                    ; on the end frame: no Up
    chart_hold 180, 240, PAD_DOWN, 2
    chart_note 236, PAD_DOWN | PAD_A, 3         ; near the end: Down held
    chart_hold 300, 400, PAD_LEFT, 4
    chart_note 330, PAD_LEFT | PAD_B, 5
    chart_note 360, PAD_LEFT | PAD_B, 6
    chart_hold 600, 660, PAD_UP, 7
    chart_note 664, PAD_UP, 8                   ; Up tap right after the Up hold
    chart_hold 720, 780, PAD_RIGHT, 9
    chart_note 720, PAD_RIGHT | PAD_A, 10       ; on the head: Right+A
    chart_hold 840, 900, PAD_DOWN, 11
    chart_hold 900, 960, PAD_RIGHT, 12          ; starts as the Down hold ends
    chart_note 900, PAD_RIGHT | PAD_B, 13
    chart_end 1000

TestPlayHold_Sounds:
    FOR N, 14
        sound CH_PULSE1, C_5 + N, 8, 2, $F3, 0
    ENDR
