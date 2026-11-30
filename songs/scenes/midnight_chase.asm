; Scene script for MidnightChase (songs/midnight_chase.py, 132 BPM, 40 bars).
; songc INCLUDEs this file inside the song's section and puts
; MidnightChase_Scene in the header. 1 beat = 27 frames.
; One night in the city, from dusk to dawn:
;   beats   0-16  intro        the default night scene, a note on the hook
;   beats  16-48  verse        navy sky, amber street lights
;   beats  48-64  pre-chorus   violet sky, green mascot, "!" on the long note
;   beats  64-96  chorus       neon: red-violet sky, pink light; green
;                              mascot under the RIGHT hold
;   beats  96-112 interlude    near black under the DOWN hold, a bright blue
;                              sky under the UP hold
;   beats 112-144 last chorus  dawn: rose sky, gold light (the key change)
;   beats 144-160 outro        morning sky, a heart, a last note
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

DEF MC_BEAT EQU 27                      ; frames per beat, for emote lengths

DEF RGB_MC_NAVY    EQU $3084            ; verse sky
DEF RGB_MC_AMBER   EQU $22DF            ; street lights
DEF RGB_MC_VIOLET  EQU $488C            ; pre-chorus sky
DEF RGB_MC_NEON    EQU $3052            ; chorus sky
DEF RGB_MC_PINK    EQU $721F            ; chorus light
DEF RGB_MC_DARK    EQU $1021            ; under the DOWN hold
DEF RGB_MC_DIM     EQU $194C
DEF RGB_MC_BLUE    EQU $720A            ; under the UP hold
DEF RGB_MC_WHITE   EQU $73FF
DEF RGB_MC_DAWN    EQU $299C            ; last chorus sky
DEF RGB_MC_GOLD    EQU $339F            ; last chorus light
DEF RGB_MC_MORNING EQU $7AD2            ; outro sky

; In scene_asm code: set the sky to RGB555 \1 and the light to RGB555 \2.
MACRO mc_colors
    ld a, SCENE_COL_SKY
    ld de, \1
    call SceneSetBGColor
    ld a, SCENE_COL_LIGHT
    ld de, \2
    call SceneSetBGColor
ENDM

; In scene_asm code: the mascot's palette (MASCOT_YELLOW / MASCOT_GREEN).
MACRO mc_mascot
    ld a, \1
    ld [wSceneMascotPal], a
ENDM

MidnightChase_Scene:
    scene_default
    scene_wait_beat 1                   ; the stutter
    scene_emote EMOTE_NOTE, MC_BEAT
    scene_wait_beat 9
    scene_emote EMOTE_NOTE, MC_BEAT

; --- Verse ----------------------------------------------------------------------
    scene_wait_beat 16
    scene_asm
        mc_colors RGB_MC_NAVY, RGB_MC_AMBER
        scene_resume
    scene_wait_beat 30                  ; the first response's top note
    scene_emote EMOTE_NOTE, MC_BEAT
    scene_wait_beat 46                  ; the B long note
    scene_emote EMOTE_HEART, MC_BEAT * 2

; --- Pre-chorus -----------------------------------------------------------------
    scene_wait_beat 48
    scene_asm
        mc_colors RGB_MC_VIOLET, RGB_MC_AMBER
        mc_mascot MASCOT_GREEN
        scene_resume
    scene_wait_beat 60                  ; the A long note
    scene_emote EMOTE_EXCLAIM, MC_BEAT * 2

; --- Chorus ---------------------------------------------------------------------
    scene_wait_beat 64
    scene_asm
        mc_colors RGB_MC_NEON, RGB_MC_PINK
        mc_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_NOTE, MC_BEAT
    scene_wait_beat 76                  ; the A long note
    scene_emote EMOTE_HEART, MC_BEAT * 2
    scene_wait_beat 80                  ; RIGHT hold: brass
    scene_asm
        mc_mascot MASCOT_GREEN
        scene_resume
    scene_emote EMOTE_EXCLAIM, MC_BEAT

; --- Interlude ------------------------------------------------------------------
    scene_wait_beat 96                  ; DOWN hold: an octave lower
    scene_asm
        mc_colors RGB_MC_DARK, RGB_MC_DIM
        mc_mascot MASCOT_YELLOW
        scene_resume
    scene_wait_beat 104                 ; UP hold: an octave higher
    scene_asm
        mc_colors RGB_MC_BLUE, RGB_MC_WHITE
        scene_resume
    scene_emote EMOTE_EXCLAIM, MC_BEAT

; --- Last chorus: dawn ----------------------------------------------------------
    scene_wait_beat 112
    scene_asm
        mc_colors RGB_MC_DAWN, RGB_MC_GOLD
        scene_resume
    scene_emote EMOTE_EXCLAIM, MC_BEAT * 2
    scene_wait_beat 124                 ; the A long note, then the stab
    scene_emote EMOTE_HEART, MC_BEAT * 2
    scene_wait_beat 128                 ; RIGHT hold: brass
    scene_asm
        mc_mascot MASCOT_GREEN
        scene_resume
    scene_emote EMOTE_NOTE, MC_BEAT

; --- Outro ----------------------------------------------------------------------
    scene_wait_beat 144
    scene_asm
        mc_colors RGB_MC_MORNING, RGB_MC_GOLD
        mc_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_HEART, MC_BEAT * 3
    scene_wait_beat 156                 ; the last long note
    scene_emote EMOTE_NOTE, MC_BEAT * 4
    scene_end
