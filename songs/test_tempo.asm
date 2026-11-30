; Test song for tests/test_play_meter.py and test_scene.py: no notes, exactly 27.4 frames a beat
; (130.79 BPM, 131 in the header), in 4/4. Ends at 5400.

INCLUDE "song.inc"

    song_meters TestTempo_Meters
    song_tempo 897843, 612307    ; 27.4 / 2 * 65536, 2^24 / 27.4
    song_begin TestTempo, "TEST TEMPO", 131, TestTempo_Audio, TestTempo_Chart, TestTempo_Sounds, TestTempo_Scene, 5400, 100

TestTempo_Audio:
    audio_header 0, 0, 0, 0

TestTempo_Meters:
    meter_map 0
    meter 0, 2, 2, 2, 2

TestTempo_Chart:
    chart_end 5400

TestTempo_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

TestTempo_Scene:
    scene_default
    scene_wait_beat 150
    scene_emote EMOTE_HEART, 30
    scene_end
