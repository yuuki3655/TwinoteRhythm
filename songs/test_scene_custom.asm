; Test song for tests/test_scene_custom.py: a custom scene (definition,
; hooks, queues, helpers): songs/scenes/test_scene_custom.asm. No music;
; 120 BPM (29.86 frames per beat), no lead-in.

INCLUDE "song.inc"

    song_begin TestSceneCustom, "TEST SCENE CUST", 120, TSC_Audio, TSC_Chart, TSC_Sounds, TestSceneCustom_Scene, 1200, 0, TestSceneCustom_SceneDef

TSC_Audio:
    audio_header 0, 0, 0, 0

TSC_Chart:
    chart_end 1200

TSC_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

INCLUDE "songs/scenes/test_scene_custom.asm"
