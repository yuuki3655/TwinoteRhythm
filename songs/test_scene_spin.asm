; Test song for tests/test_scene.py: a script loop without a wait must not
; hang the game (the interpreter stops after SCRIPT_BUDGET commands a frame).

INCLUDE "song.inc"
INCLUDE "src/scene/scene.inc"

SECTION "Test scene spin WRAM", WRAM0
wTestSceneSpins:: dw

    song_begin TestSceneSpin, "TEST SCENE SPIN", 120, TSS_Audio, TSS_Chart, TSS_Sounds, TSS_Script, 1200

TSS_Audio:
    audio_header 0, 0, 0, 0

TSS_Chart:
    chart_end 1200

TSS_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

TSS_Script:
    scene_default
.spin
    scene_asm
        ld hl, wTestSceneSpins
        inc [hl]
        jr nz, .noCarry
        inc hl
        inc [hl]
.noCarry
        scene_resume
    scene_jump .spin
