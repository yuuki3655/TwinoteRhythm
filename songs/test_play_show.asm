; A busier chart for the screenshot test:
; 120 BPM, 8th notes every 15 frames, holds with taps on top.

INCLUDE "song.inc"

    song_begin TestPlayShow, "TEST PLAY SHOW", 120, TestPlayShow_Audio, TestPlayShow_Chart, TestPlayShow_Sounds, 0, 1200

TestPlayShow_Audio:
    audio_header 0, 0, 0, 0

DEF STEP EQU 15
DEF T0 EQU 60

TestPlayShow_Chart:
    chart_note T0 + 0 * STEP, PAD_B, 0
    chart_note T0 + 2 * STEP, PAD_A, 0
    chart_note T0 + 3 * STEP, PAD_B, 0
    chart_note T0 + 4 * STEP, PAD_START, 0
    chart_note T0 + 6 * STEP, PAD_SELECT, 0
    chart_hold T0 + 8 * STEP, T0 + 15 * STEP, PAD_UP, 0
    chart_note T0 + 8 * STEP, PAD_UP | PAD_SELECT, 0
    chart_note T0 + 10 * STEP, PAD_UP | PAD_START, 0
    chart_note T0 + 11 * STEP, PAD_UP | PAD_B, 0
    chart_note T0 + 12 * STEP, PAD_UP | PAD_START, 0
    chart_note T0 + 14 * STEP, PAD_UP | PAD_A, 0
    chart_note T0 + 16 * STEP, PAD_RIGHT, 0
    chart_note T0 + 16 * STEP, PAD_A, 0
    chart_note T0 + 17 * STEP, PAD_B, 0
    chart_note T0 + 18 * STEP, PAD_START, 0
    chart_note T0 + 20 * STEP, PAD_UP, 0
    chart_note T0 + 20 * STEP, PAD_B, 0
    chart_note T0 + 22 * STEP, PAD_SELECT, 0
    chart_note T0 + 23 * STEP, PAD_START, 0
    chart_hold T0 + 24 * STEP, T0 + 31 * STEP, PAD_DOWN, 0
    chart_note T0 + 24 * STEP, PAD_DOWN | PAD_SELECT, 0
    chart_note T0 + 26 * STEP, PAD_DOWN | PAD_START, 0
    chart_note T0 + 28 * STEP, PAD_LEFT, 0
    chart_note T0 + 28 * STEP, PAD_DOWN | PAD_LEFT | PAD_B, 0
    chart_note T0 + 30 * STEP, PAD_DOWN | PAD_B, 0
    chart_note T0 + 30 * STEP, PAD_DOWN | PAD_A, 0
    chart_end T0 + 40 * STEP

TestPlayShow_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
