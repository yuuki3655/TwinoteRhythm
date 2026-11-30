; Test chart for tests/test_play_btn_hold.py: button long notes (release
; window, dropouts, pressing again near the end, other buttons during a
; button hold, a combination hold, a button hold during a D-pad hold, a
; missed one). Each part is far from the others so a test can play one part.

INCLUDE "song.inc"

    song_begin TestPlayBtnHold, "TEST BTN HOLD", 120, TestPlayBtnHold_Audio, TestPlayBtnHold_Chart, TestPlayBtnHold_Sounds, 0, 800

TestPlayBtnHold_Audio:
    audio_header 0, 0, 0, 0

TestPlayBtnHold_Chart:
    chart_hold 60, 120, PAD_A, 0
    chart_note 124, PAD_A, 1                    ; A right after the A hold
    chart_hold 180, 240, PAD_B, 2
    chart_note 210, PAD_A, 3                    ; A during the B hold
    chart_note 300, PAD_LEFT, SOUND_SILENT      ; LEFT+START hold: a Left tap
    chart_hold 300, 400, PAD_LEFT | PAD_START, 4 ; ... and a START hold
    chart_hold 460, 560, PAD_UP, 5
    chart_hold 480, 540, PAD_UP | PAD_SELECT, 6 ; SELECT hold during the Up hold
    chart_hold 640, 700, PAD_B, 7
    chart_note 670, PAD_A, 8                    ; A during the B hold
    chart_end 760

TestPlayBtnHold_Sounds:
    FOR N, 9
        sound CH_PULSE1, C_5 + N, 8, 2, $F3, 0
    ENDR
