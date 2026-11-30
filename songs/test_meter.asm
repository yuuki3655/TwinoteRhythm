; Test song for tests/test_play_meter.py: a pickup of three 8ths and meters of
; 5/4, 7/8, 2/4 and 3/2 (lines every half), 120 BPM, music from frame 160. One
; note, on the second bar line (beat 6.5), at frame 160 + 194.

INCLUDE "song.inc"

    song_meters TestMeter_Meters
    song_begin TestMeter, "TEST METER", 120, TestMeter_Audio, TestMeter_Chart, TestMeter_Sounds, 0, 1800, 160

TestMeter_Audio:
    audio_header 0, 0, 0, 0

TestMeter_Meters:
    meter_map 3
    meter 3, 2, 2, 2, 2, 2
    meter 2, 2, 2, 3
    meter 1, 2, 2
    meter 0, 4, 4, 4

TestMeter_Chart:
    chart_note 354, PAD_A, 0
    chart_end 1800

TestMeter_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
