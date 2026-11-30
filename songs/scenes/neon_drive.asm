; Scene script for NeonDrive (songs/neon_drive.py, 156 BPM, 36 bars).
; songc INCLUDEs this file inside the song's section and puts NeonDrive_Scene
; in the header. 1 beat = 23 frames.
;   beats   0-16  intro      the default night scene
;   beats  16-48  verse      loops per 4-bar phrase: a note on the call, the
;                            mascot turns green for each B/A response bar
;   beats  48-80  build      violet sky; green mascot under the RIGHT hold;
;                            notes on the D-pad call-and-response; pink light
;                            for the trill
;   beats  80-128 climax     loops per 4-bar phrase: neon magenta sky, cyan
;                            light; "!" on the phrase's stab; the last phrase
;                            (UP hold, the peak) turns the sky red
;   beats 128-144 outro      back to the night sky, a heart, a last note
; Labels are file-local, so a test song can include this file too.

INCLUDE "src/scene/scene.inc"

DEF ND_BEAT EQU 23                      ; frames per beat, for emote lengths

; frame of song beat \1 (the same rounding as scene_wait_beat)
DEF ND_VERSE_END  EQU (48 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
DEF ND_PEAK       EQU (112 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
DEF ND_CLIMAX_END EQU (128 * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)

DEF RGB_ND_VIOLET  EQU $4048            ; build sky
DEF RGB_ND_MAGENTA EQU $4874            ; climax sky
DEF RGB_ND_TEAL    EQU $3942            ; climax sky, second half of a phrase
DEF RGB_ND_RED     EQU $1896            ; the peak
DEF RGB_ND_CYAN    EQU $7FE8            ; climax light
DEF RGB_ND_PINK    EQU $695F            ; trill light

; In scene_asm code: set box color \1 (SCENE_COL_*) to RGB555 \2.
MACRO nd_color
    ld a, \1
    ld de, \2
    call SceneSetBGColor
ENDM

; In scene_asm code: carry set if the music is more than 4 frames before
; music frame \1 (scene_wait_beat may finish a frame early after a rebase;
; wSongFrame counts the lead-in too, so add SONG_LEAD).
MACRO nd_before
    ld a, [wSongFrame]
    sub LOW((\1) + SONG_LEAD - 4)
    ld a, [wSongFrame + 1]
    sbc HIGH((\1) + SONG_LEAD - 4)
ENDM

NeonDrive_Scene:
    scene_default
    scene_wait_beat 16

; --- Verse: two 4-bar phrases (call, response, call, response) -------------
.verse
    scene_rebase
    scene_emote EMOTE_NOTE, ND_BEAT
    scene_wait_beat 4                   ; response bar (B/A)
    scene_asm
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        scene_resume
    scene_wait_beat 8                   ; call bar (SELECT/START)
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        scene_resume
    scene_wait_beat 12
    scene_asm
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        scene_resume
    scene_emote EMOTE_HEART, ND_BEAT * 2
    scene_wait_beat 16
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        nd_before ND_VERSE_END
        jr nc, .toBuild
        ld hl, .verse
        jp SceneResume
.toBuild
        scene_resume

; --- Build (waits count from beat 48) ----------------------------------------
    scene_rebase
    scene_asm
        nd_color SCENE_COL_SKY, RGB_ND_VIOLET
        scene_resume
    scene_emote EMOTE_EXCLAIM, ND_BEAT
    scene_wait_beat 16                  ; beat 64: 2-bar RIGHT hold
    scene_asm
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        scene_resume
    scene_wait_beat 24                  ; beat 72: the D-pad answers the buttons
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        scene_resume
    scene_emote EMOTE_NOTE, ND_BEAT
    scene_wait_beat 26
    scene_emote EMOTE_NOTE, ND_BEAT
    scene_wait_beat 28                  ; beat 76: trill + snare roll
    scene_asm
        nd_color SCENE_COL_LIGHT, RGB_ND_PINK
        scene_resume
    scene_emote EMOTE_EXCLAIM, ND_BEAT * 4
    scene_wait_beat 32                  ; beat 80

; --- Climax: three 4-bar phrases ---------------------------------------------
.climax
    scene_rebase
    scene_asm
        nd_color SCENE_COL_LIGHT, RGB_ND_CYAN
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        nd_before ND_PEAK
        ld de, RGB_ND_MAGENTA
        jr c, .sky
        ld de, RGB_ND_RED               ; the last phrase: the peak
.sky
        ld a, SCENE_COL_SKY
        call SceneSetBGColor
        scene_resume
    scene_emote EMOTE_EXCLAIM, ND_BEAT
    scene_wait_beat 4
    scene_emote EMOTE_NOTE, ND_BEAT
    scene_wait_beat 8
    scene_asm
        ld a, MASCOT_YELLOW
        ld [wSceneMascotPal], a
        nd_before ND_PEAK
        jr nc, .peakHalf
        nd_color SCENE_COL_SKY, RGB_ND_TEAL
.peakHalf
        scene_resume
    scene_wait_beat 12
    scene_emote EMOTE_HEART, ND_BEAT * 2
    scene_wait_beat 15                  ; the phrase's last stab
    scene_emote EMOTE_EXCLAIM, ND_BEAT
    scene_wait_beat 16
    scene_asm
        nd_before ND_CLIMAX_END
        jr nc, .toOutro
        ld hl, .climax
        jp SceneResume
.toOutro
        scene_resume

; --- Outro (waits count from beat 128) ---------------------------------------
    scene_rebase
    scene_default                       ; night sky, yellow mascot
    scene_emote EMOTE_HEART, ND_BEAT * 3
    scene_wait_beat 12                  ; beat 140: the last chord
    scene_emote EMOTE_NOTE, ND_BEAT * 4
    scene_end
