; Test chart for tests/test_play_notes.py: one very long Up hold (2,500 px
; at the default speed, 312 bands): its body is drawn in every band, also
; where RenderBand's 8-bit band range per slot (wSlotBands) wraps.

INCLUDE "song.inc"

    song_begin TestPlayLongHold, "TEST LONG HOLD", 120, TestPlayLongHold_Audio, TestPlayLongHold_Chart, TestPlayLongHold_Sounds, 0, 2200

TestPlayLongHold_Audio:
    audio_header 0, 0, 0, 0

TestPlayLongHold_Chart:
    chart_hold 60, 2060, PAD_UP, 0              ; 2,500 px at 1.25 px a frame
    chart_end 2200

TestPlayLongHold_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
