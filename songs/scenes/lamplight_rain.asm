; Scene script for LamplightRain (songs/lamplight_rain.py, 86 BPM, 28 bars).
; songc INCLUDEs this file inside the song's section and puts
; LamplightRain_Scene in the header. 1 beat = 42 frames (41.7).
; A rainy night in the city, from after midnight to first light:
;   beats   0-8   intro        the default night scene, a note on the pickup
;   beats   8-40  verse        rainy blue-gray sky, warm amber windows;
;                              hearts on the long notes
;   beats  40-48  pre-chorus   indigo sky, candle-yellow windows
;   beats  48-64  chorus       muted rose-violet sky, peach light
;   beats  64-72  interlude    deep rain under the DOWN hold, dim windows
;   beats  72-88  last chorus  before dawn: slate-blue sky, gold light (the
;                              key change)
;   beats  88-100              lavender sky, green mascot under the RIGHT hold
;   beats 100-112 outro        first light, pale gold, a long heart
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

DEF LR_BEAT EQU 42                      ; frames per beat, for emote lengths

DEF RGB_LR_RAIN     EQU $3926           ; verse sky
DEF RGB_LR_WINDOW   EQU $2A9F           ; warm windows
DEF RGB_LR_INDIGO   EQU $40A7           ; pre-chorus sky
DEF RGB_LR_CANDLE   EQU $331F
DEF RGB_LR_ROSE     EQU $40EE           ; chorus sky
DEF RGB_LR_PEACH    EQU $46BF           ; chorus light
DEF RGB_LR_DEEP     EQU $2062           ; under the DOWN hold
DEF RGB_LR_DIM      EQU $214C
DEF RGB_LR_PREDAWN  EQU $518A           ; last chorus sky
DEF RGB_LR_GOLD     EQU $335F           ; last chorus light
DEF RGB_LR_LAVENDER EQU $61D2           ; under the RIGHT hold
DEF RGB_LR_FIRST    EQU $6AD8           ; outro sky: first light
DEF RGB_LR_PALE     EQU $53BF

; In scene_asm code: set the sky to RGB555 \1 and the light to RGB555 \2.
MACRO lr_colors
    ld a, SCENE_COL_SKY
    ld de, \1
    call SceneSetBGColor
    ld a, SCENE_COL_LIGHT
    ld de, \2
    call SceneSetBGColor
ENDM

; In scene_asm code: the mascot's palette (MASCOT_YELLOW / MASCOT_GREEN).
MACRO lr_mascot
    ld a, \1
    ld [wSceneMascotPal], a
ENDM

LamplightRain_Scene:
    scene_default
    scene_wait_beat 7                   ; the pickup
    scene_emote EMOTE_NOTE, LR_BEAT * 2

; --- Verse ----------------------------------------------------------------------
    scene_wait_beat 8
    scene_asm
        lr_colors RGB_LR_RAIN, RGB_LR_WINDOW
        scene_resume
    scene_wait_beat 9                   ; the first long note
    scene_emote EMOTE_HEART, LR_BEAT * 2
    scene_wait_beat 22                  ; the F long note
    scene_emote EMOTE_NOTE, LR_BEAT * 2
    scene_wait_beat 34                  ; the G long note (the maj7)
    scene_emote EMOTE_HEART, LR_BEAT * 2

; --- Pre-chorus -----------------------------------------------------------------
    scene_wait_beat 40
    scene_asm
        lr_colors RGB_LR_INDIGO, RGB_LR_CANDLE
        scene_resume
    scene_wait_beat 46                  ; the D long note
    scene_emote EMOTE_EXCLAIM, LR_BEAT * 2

; --- Chorus ---------------------------------------------------------------------
    scene_wait_beat 48
    scene_asm
        lr_colors RGB_LR_ROSE, RGB_LR_PEACH
        scene_resume
    scene_emote EMOTE_NOTE, LR_BEAT
    scene_wait_beat 60                  ; the Eb long note
    scene_emote EMOTE_HEART, LR_BEAT * 3

; --- Interlude ------------------------------------------------------------------
    scene_wait_beat 64                  ; DOWN hold: an octave lower
    scene_asm
        lr_colors RGB_LR_DEEP, RGB_LR_DIM
        scene_resume

; --- Last chorus: before dawn ---------------------------------------------------
    scene_wait_beat 72
    scene_asm
        lr_colors RGB_LR_PREDAWN, RGB_LR_GOLD
        scene_resume
    scene_emote EMOTE_EXCLAIM, LR_BEAT * 2
    scene_wait_beat 84                  ; the Eb long note
    scene_emote EMOTE_HEART, LR_BEAT * 2
    scene_wait_beat 88                  ; RIGHT hold: brass
    scene_asm
        lr_colors RGB_LR_LAVENDER, RGB_LR_GOLD
        lr_mascot MASCOT_GREEN
        scene_resume
    scene_emote EMOTE_NOTE, LR_BEAT
    scene_wait_beat 100                 ; the last chorus's last note
    scene_asm
        lr_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_HEART, LR_BEAT * 3

; --- Outro: first light ---------------------------------------------------------
    scene_wait_beat 104
    scene_asm
        lr_colors RGB_LR_FIRST, RGB_LR_PALE
        scene_resume
    scene_wait_beat 109                 ; the last long note
    scene_emote EMOTE_HEART, LR_BEAT * 3
    scene_end
