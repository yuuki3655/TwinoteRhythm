; Test song for tests/test_scene_custom.py: a reskin. The scene definition
; replaces the mascot's tiles, the box palette and OBJ palette 0, and keeps
; only the mascot and the equalizer; the default code animates them.
; No music; 120 BPM; no script (the default scene shows at once).

INCLUDE "song.inc"
INCLUDE "src/scene/scene.inc"

DEF SKIN_MASCOT_TILE EQU T_MASCOT_TOP - SCENE_FIRST_TILE
DEF SKIN_MASCOT_TILES EQU T_MASCOT_BOTTOM - T_MASCOT_TOP + 1

    song_begin TestSceneSkin, "TEST SCENE SKIN", 120, TSK_Audio, TSK_Chart, TSK_Sounds, 0, 1200, 0, TSK_SceneDef

TSK_Audio:
    audio_header 0, 0, 0, 0

TSK_Chart:
    chart_end 1200

TSK_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

TSK_SceneDef::
    scene_def_show   SCENE_SHOW_MASCOT | SCENE_SHOW_EQ
    scene_def_tiles  TSK_MascotTiles, SKIN_MASCOT_TILE, SKIN_MASCOT_TILES
    scene_def_bgpal  TSK_BoxPal
    scene_def_objpal TSK_MascotPal, 0, 1
    scene_def_end

TSK_BoxPal::
    dw $1021, $30A4, $03E0, $7FFF       ; green sky, white light
TSK_MascotPal::
    dw $0000, $0000, $001F, $7C00

TSK_MascotTiles::                       ; mascot tile n: every byte $E0 + n
    FOR N, SKIN_MASCOT_TILES
        ds 16, $E0 + N
    ENDR
