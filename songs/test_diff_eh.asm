; Test song for tests/test_difficulty.py: only EASY and HARD charts (no
; NORMAL), so NORMAL falls back to EASY.

INCLUDE "song.inc"

    song_album "TEST ALBUM A"   ; for the album tests in tests/test_menu.py
    song_chart EASY, 3, TestDiffEH_ChartEasy
    song_chart HARD, 7, TestDiffEH_ChartHard
    song_begin TestDiffEH, "TEST DIFF EH", 120, TestDiffEH_Audio, 0, TestDiffEH_Sounds, 0, 600

TestDiffEH_Audio:
    audio_header 0, 0, 0, 0

TestDiffEH_ChartEasy:
    chart_note 300, PAD_A, 0
    chart_end 600

TestDiffEH_ChartHard:
    chart_note 300, PAD_A, 0
    chart_note 330, PAD_B, 0
    chart_end 600

TestDiffEH_ChartEnd:

TestDiffEH_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
