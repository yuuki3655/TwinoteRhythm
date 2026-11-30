; Test song for tests/test_scene.py: a scene script that uses every command.
; No music; 120 BPM (29.86 frames per beat).

INCLUDE "song.inc"
INCLUDE "src/scene/scene.inc"

SECTION "Test scene WRAM", WRAM0
wTestSceneMarker::   db         ; $5A once the first scene_asm block ran
wTestSceneAsmFrame:: dw         ; wSceneFrame when it ran
wTestSceneLoops::    db         ; loop iterations

    song_begin TestScene, "TEST SCENE", 120, TestScene_Audio, TestScene_Chart, TestScene_Sounds, TestScene_Script, 1200

TestScene_Audio:
    audio_header 0, 0, 0, 0

TestScene_Chart:
    chart_end 1200

TestScene_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0

TestScene_Script:
    scene_wait_frame 30
    scene_default                       ; frame 30: the mascot appears
    scene_emote EMOTE_NOTE, 20          ; frames 30-49
    scene_wait_beat 4                   ; frame 119
    scene_emote EMOTE_EXCLAIM, 10       ; frames 119-128
    scene_asm
        ld a, $5A
        ld [wTestSceneMarker], a
        ld a, [wSceneFrame]
        ld [wTestSceneAsmFrame], a
        ld a, [wSceneFrame + 1]
        ld [wTestSceneAsmFrame + 1], a
        xor a
        ld [wTestSceneLoops], a
        scene_resume
    scene_wait_frame 200
    scene_rebase                        ; nearest beat: 7 (frame 209)
.loop
    scene_wait_beat 1                   ; one beat after the base
    scene_emote EMOTE_HEART, 10
    scene_asm                           ; 3 times round, then stop
        ld hl, wTestSceneLoops
        inc [hl]
        ld a, [hl]
        ld hl, .again
        cp 3
        jp c, SceneResume
        ld hl, .stop
        jp SceneResume
.again
    scene_rebase
    scene_jump .loop
.stop
    scene_end
    scene_emote EMOTE_EXCLAIM, 255      ; never runs
