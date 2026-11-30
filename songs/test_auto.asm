; Test song for tests/test_auto.py: auto notes (song.inc). Silent
; music, a 100-frame lead-in, NORMAL and EASY charts, each with its own auto
; note list. Sound 0 (pulse 1) is the notes' sound, 1-3 (pulse 2, noise)
; the auto notes', so the two are told apart by their channel.

INCLUDE "song.inc"

    song_album "TEST ALBUM B"   ; for the album tests in tests/test_menu.py
    song_chart EASY, 2, TestAuto_ChartEasy
    song_autos EASY, TestAuto_AutosEasy
    song_autos NORMAL, TestAuto_Autos
    song_begin TestAuto, "TEST AUTO", 120, TestAuto_Audio, TestAuto_Chart, TestAuto_Sounds, 0, 600, 100, 0, 5

TestAuto_Audio:
    audio_header 0, 0, 0, 0

TestAuto_ChartEasy:
    chart_note 200, PAD_A, 0
    chart_end 600

TestAuto_Chart:
    chart_note 200, PAD_A, 0
    chart_note 400, PAD_B, 0
    chart_end 600

TestAuto_ChartEnd:

; EASY leaves out the B note at 400: it plays by itself.
TestAuto_AutosEasy:
    chart_auto 150, 1
    chart_auto 400, 0
    chart_end 600

; 50 is in the lead-in (a preview starts after it); two at 250, on two
; channels.
TestAuto_Autos:
    chart_auto 50, 1
    chart_auto 150, 1
    chart_auto 250, 2
    chart_auto 250, 3
    chart_auto 300, 1
    chart_auto 350, 1
    chart_end 600

TestAuto_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
    sound CH_PULSE2, E_5, 10, 2, $F3, 0
    sound CH_NOISE, $44, 6, 0, $A1, 0
    sound CH_PULSE2, G_5, 12, 2, $F3, 0
