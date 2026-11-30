; Scene script for StarlitLullaby (songs/starlit_lullaby.py, 88 BPM, 3/4,
; 30 bars). songc INCLUDEs this file inside the song's section and puts
; StarlitLullaby_Scene in the header. 1 beat = 41 frames, 1 bar = 3 beats.
;   beats  0-12  intro    the default night scene, a note when the tune starts
;   beats 12-36  A        loops per 4-bar phrase: a note at the start, a
;                         heart on the phrase's long last note
;   beats 36-60  B        pale cyan light with a green mascot for the music
;                         box (RIGHT hold), lavender for the whisper (LEFT),
;                         the deep sky for the cello (DOWN hold)
;   beats 60-84  A'       the same loop; under the UP hold (beats 60-66) the
;                         sky lightens and the stars shine
;   beats 84-90  outro    deep sky, a long heart: good night
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

DEF SL_BEAT EQU 41                      ; frames per beat, for emote lengths

; frames of song beats (the same rounding as scene_wait_beat)
DEF SL_A_END     EQU (36 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
DEF SL_A2_START  EQU (60 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
DEF SL_STARS_END EQU (72 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
DEF SL_A2_END    EQU (84 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)

DEF RGB_SL_LIGHT    EQU $3B7F           ; the default moon/window light
DEF RGB_SL_STARSKY  EQU $5106           ; under the UP hold
DEF RGB_SL_STARS    EQU $63FF
DEF RGB_SL_MUSICBOX EQU $7FD4           ; pale cyan
DEF RGB_SL_WHISPER  EQU $7E98           ; lavender

; In scene_asm code: set box color \1 (SCENE_COL_*) to RGB555 \2.
MACRO sl_color
    ld a, \1
    ld de, \2
    call SceneSetBGColor
ENDM

; In scene_asm code: carry set if the music is more than 4 frames before
; music frame \1 (scene_wait_beat may finish a frame early after a rebase;
; wSongFrame counts the lead-in too, so add SONG_LEAD).
MACRO sl_before
    ld a, [wSongFrame]
    sub LOW((\1) + SONG_LEAD - 4)
    ld a, [wSongFrame + 1]
    sbc HIGH((\1) + SONG_LEAD - 4)
ENDM

StarlitLullaby_Scene:
    scene_default
    scene_wait_beat 6                   ; the first note
    scene_emote EMOTE_NOTE, SL_BEAT * 2
    scene_wait_beat 12

; --- A and A': one 4-bar phrase per pass ----------------------------------------
.tune
    scene_rebase
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        sl_before SL_A2_START           ; under the UP hold: starlight
        jr c, .plain
        sl_before SL_STARS_END
        jr nc, .plain
        sl_color SCENE_COL_SKY, RGB_SL_STARSKY
        sl_color SCENE_COL_LIGHT, RGB_SL_STARS
        jr .colored
.plain
        sl_color SCENE_COL_SKY, RGB_SKY
        sl_color SCENE_COL_LIGHT, RGB_SL_LIGHT
.colored
        scene_resume
    scene_emote EMOTE_NOTE, SL_BEAT
    scene_wait_beat 9                   ; the phrase's long last note
    scene_emote EMOTE_HEART, SL_BEAT * 2
    scene_wait_beat 12
    scene_asm
        sl_before SL_A_END              ; still in A: next phrase
        jr c, .again
        sl_before SL_A2_START           ; A is over: B
        jr c, .toB
        sl_before SL_A2_END             ; still in A': next phrase
        jr nc, .toOutro
.again
        ld hl, .tune
        jp SceneResume
.toB
        ld hl, .b
        jp SceneResume
.toOutro
        scene_resume

; --- Outro (beats 84-90) ----------------------------------------------------------
    scene_asm
        sl_color SCENE_COL_SKY, RGB_SKY_DEEP
        sl_color SCENE_COL_LIGHT, RGB_SL_LIGHT
        scene_resume
    scene_emote EMOTE_HEART, SL_BEAT * 6
    scene_end

; --- B (beats 36-60): the shifters get colors ------------------------------------
.b
    scene_rebase
    scene_asm                           ; RIGHT hold: the music box
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        sl_color SCENE_COL_LIGHT, RGB_SL_MUSICBOX
        scene_resume
    scene_emote EMOTE_NOTE, SL_BEAT
    scene_wait_beat 6                   ; LEFT hold: a whisper
    scene_asm
        sl_color SCENE_COL_LIGHT, RGB_SL_WHISPER
        scene_resume
    scene_wait_beat 12                  ; DOWN hold: the cello, 4 bars
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        sl_color SCENE_COL_SKY, RGB_SKY_DEEP
        sl_color SCENE_COL_LIGHT, RGB_SL_LIGHT
        scene_resume
    scene_emote EMOTE_NOTE, SL_BEAT * 2
    scene_wait_beat 21                  ; the B+A chord
    scene_emote EMOTE_HEART, SL_BEAT * 3
    scene_wait_beat 24
    scene_jump .tune
