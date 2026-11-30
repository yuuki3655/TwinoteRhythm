; Test song for tests/test_difficulty.py: three charts on silent music, told
; apart by their notes: EASY 1 (A), NORMAL 2 (A, B), HARD 3 (A, B, SELECT).

INCLUDE "song.inc"

    song_album "TEST ALBUM A"   ; for the album tests in tests/test_menu.py
    song_chart EASY, 2, TestDiff_ChartEasy
    song_chart HARD, 10, TestDiff_ChartHard
    song_begin TestDiff, "TEST DIFF", 120, TestDiff_Audio, TestDiff_Chart, TestDiff_Sounds, 0, 600, 0, 0, 5

TestDiff_Audio:
    audio_header 0, 0, 0, 0

TestDiff_ChartEasy:
    chart_note 300, PAD_A, 0
    chart_end 600

TestDiff_Chart:
    chart_note 300, PAD_A, 0
    chart_note 330, PAD_B, 0
    chart_end 600

TestDiff_ChartHard:
    chart_note 300, PAD_A, 0
    chart_note 330, PAD_B, 0
    chart_note 360, PAD_SELECT, 0
    chart_end 600

TestDiff_ChartEnd:

TestDiff_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
