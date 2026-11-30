; Scene script for SunriseDash (songs/sunrise_dash.py, 168 BPM, 48 bars).
; songc INCLUDEs this file inside the song's section and puts
; SunriseDash_Scene in the header. 1 beat = 21.3 frames.
; One summer day, from sunrise to festival night:
;   beats   0-16  intro        the default night scene, a note on the hook
;   beats  16-48  verse        sunrise: rose-orange sky, pale yellow light
;   beats  48-64  pre-chorus   golden sky, white light, green mascot
;   beats  64-96  chorus       blue noon sky, sunny yellow light; green
;                              mascot under the RIGHT hold
;   beats  96-112 interlude    deep teal under the DOWN hold, bright cyan
;                              under the UP hold
;   beats 112-128 verse 2      afternoon lavender, peach light
;   beats 128-144 pre-chorus   sunset red, gold light
;   beats 144-176 last chorus  festival night: violet sky, lantern orange
;                              (the key change)
;   beats 176-192 outro        fireworks: navy sky, pink light, a last note
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

DEF SD_BEAT EQU 21                      ; frames per beat, for emote lengths

DEF RGB_SD_SUNRISE  EQU $29DF           ; verse sky
DEF RGB_SD_PALE     EQU $43BF           ; verse light
DEF RGB_SD_GOLDSKY  EQU $1ADF           ; pre-chorus sky
DEF RGB_SD_WHITE    EQU $7FFF
DEF RGB_SD_NOON     EQU $7ECC           ; chorus sky
DEF RGB_SD_SUN      EQU $139F           ; chorus light
DEF RGB_SD_TEAL     EQU $3102           ; under the DOWN hold
DEF RGB_SD_DIM      EQU $4A08
DEF RGB_SD_CYAN     EQU $7F8E           ; under the UP hold
DEF RGB_SD_LAVENDER EQU $7A52           ; verse 2 sky
DEF RGB_SD_PEACH    EQU $4B1F           ; verse 2 light
DEF RGB_SD_SUNSET   EQU $215C           ; pre-chorus 2 sky
DEF RGB_SD_GOLD     EQU $235F
DEF RGB_SD_FESTIVAL EQU $58D4           ; last chorus sky
DEF RGB_SD_LANTERN  EQU $1A9F           ; last chorus light
DEF RGB_SD_NAVY     EQU $3884           ; outro sky
DEF RGB_SD_PINK     EQU $6A1F           ; fireworks

; In scene_asm code: set the sky to RGB555 \1 and the light to RGB555 \2.
MACRO sd_colors
    ld a, SCENE_COL_SKY
    ld de, \1
    call SceneSetBGColor
    ld a, SCENE_COL_LIGHT
    ld de, \2
    call SceneSetBGColor
ENDM

; In scene_asm code: the mascot's palette (MASCOT_YELLOW / MASCOT_GREEN).
MACRO sd_mascot
    ld a, \1
    ld [wSceneMascotPal], a
ENDM

SunriseDash_Scene:
    scene_default
    scene_wait_beat 1                   ; the hook's top note
    scene_emote EMOTE_NOTE, SD_BEAT
    scene_wait_beat 14                  ; the stutter
    scene_emote EMOTE_NOTE, SD_BEAT

; --- Verse: sunrise -------------------------------------------------------------
    scene_wait_beat 16
    scene_asm
        sd_colors RGB_SD_SUNRISE, RGB_SD_PALE
        scene_resume
    scene_wait_beat 24                  ; the first response
    scene_emote EMOTE_NOTE, SD_BEAT
    scene_wait_beat 46                  ; the B5 long note
    scene_emote EMOTE_HEART, SD_BEAT * 2

; --- Pre-chorus -----------------------------------------------------------------
    scene_wait_beat 48
    scene_asm
        sd_colors RGB_SD_GOLDSKY, RGB_SD_WHITE
        sd_mascot MASCOT_GREEN
        scene_resume
    scene_wait_beat 60                  ; the E6 long note
    scene_emote EMOTE_EXCLAIM, SD_BEAT * 2

; --- Chorus: noon ---------------------------------------------------------------
    scene_wait_beat 64
    scene_asm
        sd_colors RGB_SD_NOON, RGB_SD_SUN
        sd_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_NOTE, SD_BEAT
    scene_wait_beat 72                  ; the A6 at the top
    scene_emote EMOTE_HEART, SD_BEAT * 2
    scene_wait_beat 80                  ; RIGHT hold: brass
    scene_asm
        sd_mascot MASCOT_GREEN
        scene_resume
    scene_emote EMOTE_EXCLAIM, SD_BEAT
    scene_wait_beat 88                  ; the A6 long note
    scene_emote EMOTE_HEART, SD_BEAT * 2

; --- Interlude ------------------------------------------------------------------
    scene_wait_beat 96                  ; DOWN hold: an octave lower
    scene_asm
        sd_colors RGB_SD_TEAL, RGB_SD_DIM
        sd_mascot MASCOT_YELLOW
        scene_resume
    scene_wait_beat 104                 ; UP hold: an octave higher
    scene_asm
        sd_colors RGB_SD_CYAN, RGB_SD_WHITE
        scene_resume
    scene_emote EMOTE_EXCLAIM, SD_BEAT

; --- Verse 2: afternoon ---------------------------------------------------------
    scene_wait_beat 112                 ; LEFT hold: thin
    scene_asm
        sd_colors RGB_SD_LAVENDER, RGB_SD_PEACH
        scene_resume
    scene_emote EMOTE_NOTE, SD_BEAT
    scene_wait_beat 126                 ; the B5 long note
    scene_emote EMOTE_HEART, SD_BEAT * 2

; --- Pre-chorus 2: sunset -------------------------------------------------------
    scene_wait_beat 128
    scene_asm
        sd_colors RGB_SD_SUNSET, RGB_SD_GOLD
        sd_mascot MASCOT_GREEN
        scene_resume
    scene_wait_beat 140                 ; the F#6 long note: the turn
    scene_emote EMOTE_EXCLAIM, SD_BEAT * 2

; --- Last chorus: festival night ------------------------------------------------
    scene_wait_beat 144
    scene_asm
        sd_colors RGB_SD_FESTIVAL, RGB_SD_LANTERN
        sd_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_EXCLAIM, SD_BEAT * 2
    scene_wait_beat 158                 ; the stab
    scene_emote EMOTE_NOTE, SD_BEAT
    scene_wait_beat 160                 ; RIGHT hold: brass
    scene_asm
        sd_mascot MASCOT_GREEN
        scene_resume
    scene_wait_beat 168                 ; the long note
    scene_emote EMOTE_HEART, SD_BEAT * 2

; --- Outro: fireworks -----------------------------------------------------------
    scene_wait_beat 176
    scene_asm
        sd_colors RGB_SD_NAVY, RGB_SD_PINK
        sd_mascot MASCOT_YELLOW
        scene_resume
    scene_emote EMOTE_HEART, SD_BEAT * 3
    scene_wait_beat 188                 ; UP hold: the last long note
    scene_emote EMOTE_NOTE, SD_BEAT * 4
    scene_end
