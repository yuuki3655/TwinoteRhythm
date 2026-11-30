; Test song for tests/test_scene.py: the FirstSteps scene script
; (songs/scenes/first_steps.asm) at the song's tempo, without its music.

INCLUDE "song.inc"

    song_begin TestSceneFirstSteps, "TEST SCENE FS", 120, TSF_Audio, TSF_Chart, TSF_Sounds, FirstSteps_Scene, 2000

TSF_Audio:
    audio_header 0, 0, 0, 0

TSF_Chart:
    chart_end 2000

TSF_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

INCLUDE "songs/scenes/first_steps.asm"
