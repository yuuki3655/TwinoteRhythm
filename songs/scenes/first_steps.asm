; Scene script for FirstSteps (songs/first_steps.py, 120 BPM). songc INCLUDEs
; this file inside the song's section and puts FirstSteps_Scene in the header.
; The song is a 16-beat phrase played 4 times; the script loops once per phrase:
;   beat  0  bar 1: pulse lead          -> yellow mascot, night sky
;   beat  4  bar 2: an octave higher    -> a note bubble
;   beat  8  bar 3: wave voice          -> "!" for one beat, green mascot
;   beat 12  bar 4: an octave lower     -> deep blue sky for the bar
;   beat 14  LEFT+B: back to the pulse  -> a heart
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

FirstSteps_Scene:
    scene_default
.phrase
    scene_rebase                        ; waits below count from this beat
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        ld a, SCENE_COL_SKY
        ld de, RGB_SKY
        call SceneSetBGColor
        scene_resume
    scene_wait_beat 4
    scene_emote EMOTE_NOTE, 30
    scene_wait_beat 8
    scene_emote EMOTE_EXCLAIM, 30       ; one beat
    scene_asm
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        scene_resume
    scene_wait_beat 12
    scene_asm
        ld a, SCENE_COL_SKY
        ld de, RGB_SKY_DEEP
        call SceneSetBGColor
        scene_resume
    scene_wait_beat 14
    scene_emote EMOTE_HEART, 30
    scene_wait_beat 16
    scene_jump .phrase
