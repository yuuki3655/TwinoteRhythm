; Test song for tests/test_scene_custom.py: a scene definition with an
; unknown entry. Entries before it are used, the rest is ignored, and
; wSceneDefError is set.

INCLUDE "song.inc"
INCLUDE "src/scene/scene.inc"

    song_begin TestSceneBadDef, "TEST SCENE BAD", 120, TSB_Audio, TSB_Chart, TSB_Sounds, 0, 600, 0, TSB_SceneDef

TSB_Audio:
    audio_header 0, 0, 0, 0

TSB_Chart:
    chart_end 600

TSB_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

TSB_SceneDef::
    scene_def_show SCENE_SHOW_EQ        ; used
    db $7F, 0, 0, 0                     ; unknown: stops here
    scene_def_show SCENE_SHOW_ALL       ; ignored
    scene_def_end
