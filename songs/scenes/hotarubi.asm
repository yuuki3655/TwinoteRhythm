; Scene for Hotarubi (songs/hotarubi.py, 72 BPM, 22 bars).
; songc INCLUDEs this file inside the song's section and puts
; Hotarubi_Scene and Hotarubi_SceneDef in the header.
; 1 beat = 49.77 frames.
;
; A custom scene (docs/custom-scenes.md): a garden pond on a summer night,
; a stone lantern on the near bank, reeds, a tree line on the far shore
; (songs/scenes/hotarubi/make_art.py draws the art). The moon crosses the
; sky through the song and shimmers in the water; fireflies drift and
; blink over the pond; every hit sends a ripple across the water and makes
; the fireflies glow. The sky (and its shimmer on the water) fades slowly
; from one color to the next, section by section:
;   beats  0-8    intro       dusk: a rose sky, the lantern not lit yet,
;                             one firefly, then two
;   beats  8-24   A           evening: the lantern is lit, the stars come
;                             out, four fireflies
;   beats 24-40   A'          night, six fireflies
;   beats 40-56   B           a moonlit blue night, eight fireflies
;   beats 56-64   interlude   midnight, the darkest sky, four fireflies
;   beats 64-80   dawn        the yo scale: every firefly (ten), the sky
;                             turning violet, rose, then peach; the moon pales
;   beats 80-88   outro       morning gold: the fireflies leave, the moon and
;                             its reflection fade
;
; Scene tiles: 0-28 box, 30-39 sprites (sprites.png).
; OAM slots: 0-3 moon, 4-5 its reflection, 6-9 ripples, 10-19 fireflies.

INCLUDE "src/scene/scene.inc"
INCLUDE "{SONG_GFX_DIR}/gfx.inc"

; scene tiles
DEF HB_T_SPRITES EQU 30                 ; sprites.png from here
DEF HB_T_MOON    EQU HB_T_SPRITES + 0   ; 4 tiles: top left, top right, bottom left, bottom right
DEF HB_T_REFL    EQU HB_T_SPRITES + 4   ; 2 tiles
DEF HB_T_FLY     EQU HB_T_SPRITES + 6   ; + 0 bright, + 1 dim
DEF HB_T_RIPPLE  EQU HB_T_SPRITES + 8   ; + 0 small ring, + 1 large ring's left half
ASSERT SCENEGFX_BOX_TILES <= HB_T_SPRITES, "the box has too many tiles"
ASSERT HB_T_SPRITES + SCENEGFX_SPRITES_TILES <= SCENE_TILES

; OBJ palettes (sprites.png: 0-4; 5 is the ripple fading, below)
DEF HB_P_MOON    EQU 0
DEF HB_P_REFL    EQU 1
DEF HB_P_FLY     EQU 2
DEF HB_P_FLY_DIM EQU 3
DEF HB_P_RIPPLE  EQU 4
DEF HB_P_RIP_DIM EQU 5

; OAM slots
DEF HB_S_MOON    EQU 0
DEF HB_S_REFL    EQU 4
DEF HB_S_RIPPLE  EQU 6                  ; 2 per ripple
DEF HB_S_FLY     EQU 10
DEF HB_FLIES     EQU 10
DEF HB_RIPPLES   EQU 2

DEF OAM_Y_OFS EQU 16                    ; OAM coordinates = screen + these
DEF OAM_X_OFS EQU 8
DEF OAM_BEHIND EQU $80                  ; OAM attribute: behind BG colors 1-3
DEF OAM_XFLIP  EQU $20

; screen position of the box (x 88, y 16); everything below is in box pixels
DEF HB_BOX_X EQU 88
DEF HB_BOX_Y EQU 16

; The moon's reflection: under the moon, at these rows of the water.
DEF HB_REFL_Y0 EQU 32
DEF HB_REFL_Y1 EQU 38
DEF HB_REFL_DX EQU 4                    ; moon sprite x + this

; Fireflies: their light stays at x HB_FX_MIN-HB_FX_MAX, y HB_FY_MIN-HB_FY_MAX
; (the sprite is drawn 3 px left and 4 px up of it, inside the box).
DEF HB_FX_MIN EQU 8
DEF HB_FX_MAX EQU 62
DEF HB_FY_MIN EQU 12
DEF HB_FY_MAX EQU 45
DEF HB_TURN_ODDS EQU 63                 ; a firefly turns when (rand & 63) == its number
DEF HB_MAX_STEPS EQU 2                  ; frames of motion per update at most
DEF HB_GLOW_FRAMES EQU 14               ; a hit: every firefly bright

; Ripples: born at x HB_RIP_X0 + 0..22, y HB_RIP_Y0 + 0..7 (their centre)
DEF HB_RIP_X0 EQU 28
DEF HB_RIP_Y0 EQU 34
DEF HB_RIP_SMALL EQU 10                 ; ages (frames): small ring until here,
DEF HB_RIP_FADE  EQU 26                 ; large ring, then fading,
DEF HB_RIP_LIFE  EQU 44                 ; then gone

DEF HB_SKY_FRAMES EQU 20                ; frames per step of a sky fade
DEF HB_MOON_BEATS EQU 90                ; the moon's path: beats 0-89

; wSceneUser
RSSET 0
DEF HB_COUNT    RB 1                    ; fireflies the script wants (0-10)
DEF HB_COMBO    RB 1                    ; wCombo seen last
DEF HB_GLOW     RB 1                    ; frames left of a hit's glow
DEF HB_STEPS    RB 1                    ; frames of motion left in this update
DEF HB_INDEX    RB 1                    ; firefly being moved or drawn
DEF HB_TURN     RB 1                    ; the firefly that may turn in this step
DEF HB_TICK     RB 1                    ; song frame / 4, for drawing
DEF HB_SKY_CUR  RB 1                    ; sky ramp: the colors shown,
DEF HB_SKY_TGT  RB 1                    ; the colors to fade to,
DEF HB_SKY_WAIT RB 1                    ; frames to the next step
DEF HB_NO_REFL  RB 1                    ; 1: the moon's reflection is gone
DEF HB_RIP_NEXT RB 1                    ; the ripple a hit starts
DEF HB_MOON_X   RB 1                    ; the moon's sprite, box pixels
DEF HB_RIPS     RB 0                    ; HB_RIPPLES ripples:
DEF R_AGE EQU 0                         ; frames since the hit (0 = none)
DEF R_X   EQU 1
DEF R_Y   EQU 2
DEF R_SIZE EQU 3
RSSET _RS + HB_RIPPLES * R_SIZE
DEF HB_FLYS     RB 0                    ; HB_FLIES fireflies:
DEF F_XSUB  EQU 0
DEF F_X     EQU 1                       ; 0: not born yet
DEF F_YSUB  EQU 2
DEF F_Y     EQU 3
DEF F_VX    EQU 4                       ; signed, 1/256 px a frame
DEF F_VY    EQU 5
DEF F_PHASE EQU 6                       ; where it is in its blinking
DEF F_SIZE  EQU 7
RSSET _RS + HB_FLIES * F_SIZE
ASSERT _RS <= SCENE_USER_SIZE

; colors: 8-bit RGB to RGB555
MACRO hb_dw_rgb                         ; r, g, b
    dw ((\1) >> 3) | (((\2) >> 3) << 5) | (((\3) >> 3) << 10)
ENDM

Hotarubi_SceneDef:
    scene_def_show   0                  ; no default components
    scene_def_tiles  HB_BoxTiles, 0, SCENEGFX_BOX_TILES
    scene_def_tiles  HB_SpriteTiles, HB_T_SPRITES, SCENEGFX_SPRITES_TILES
    scene_def_box    HB_BoxMap, HB_BoxAttr
    scene_def_bgpal  HB_BoxPal
    scene_def_objpal HB_SpritePal, 0, SCENEGFX_SPRITES_PALS
    scene_def_objpal HB_RippleDimPal, HB_P_RIP_DIM, 1
    scene_def_update HB_Update
    scene_def_end

; --- Script ----------------------------------------------------------------------

; The sky ramp: (sky, light) per entry; the light is the stars' and the
; lantern's. Entry 0 is dusk with the lantern not lit (the light is the sky).
HB_SkyRamp:
    hb_dw_rgb 178, 112, 152             ; 0 dusk
    hb_dw_rgb 178, 112, 152
    hb_dw_rgb 160, 100, 154             ; 1 the lantern is lit
    hb_dw_rgb 255, 196, 104
    hb_dw_rgb 132, 90, 156              ; 2 evening
    hb_dw_rgb 255, 204, 112
    hb_dw_rgb 108, 84, 154              ; 3
    hb_dw_rgb 255, 212, 120
    hb_dw_rgb 88, 82, 152               ; 4 night
    hb_dw_rgb 255, 220, 130
    hb_dw_rgb 76, 82, 150               ; 5 moonlit blue
    hb_dw_rgb 255, 226, 140
    hb_dw_rgb 62, 68, 138               ; 6 midnight
    hb_dw_rgb 255, 234, 164
    hb_dw_rgb 90, 80, 152               ; 7 dawn: violet
    hb_dw_rgb 255, 228, 156
    hb_dw_rgb 128, 96, 158              ; 8
    hb_dw_rgb 255, 222, 156
    hb_dw_rgb 176, 118, 158             ; 9 rose
    hb_dw_rgb 255, 216, 156
    hb_dw_rgb 214, 146, 150             ; 10 peach
    hb_dw_rgb 255, 212, 164
    hb_dw_rgb 236, 180, 148             ; 11 morning
    hb_dw_rgb 255, 218, 178
    hb_dw_rgb 246, 208, 162             ; 12 gold: the stars are gone
    hb_dw_rgb 252, 222, 184
DEF HB_SKY_STEPS EQU (@ - HB_SkyRamp) / 4

; Fade the sky to ramp entry \1 (HB_SkyRamp) and keep \2 fireflies.
MACRO hb_night
    ASSERT (\1) < HB_SKY_STEPS && (\2) <= HB_FLIES
    scene_set HB_SKY_TGT, \1
    scene_set HB_COUNT, \2
ENDM

Hotarubi_Scene:
    scene_default                       ; the definition's colors
    scene_call HB_SkyNow                ; dusk (ramp entry 0) at once
    hb_night 0, 1
    scene_wait_beat 4
    hb_night 0, 2
    scene_wait_beat 8                   ; A: the lantern is lit, stars
    hb_night 3, 4
    scene_wait_beat 24                  ; A': night
    hb_night 4, 6
    scene_wait_beat 40                  ; B: a moonlit night
    hb_night 5, 8
    scene_wait_beat 56                  ; interlude: midnight
    hb_night 6, 4
    scene_wait_beat 64                  ; dawn: every firefly
    hb_night 7, 10
    scene_wait_beat 68
    hb_night 8, 10
    scene_wait_beat 72
    hb_night 9, 8
    scene_call HB_MoonPale
    scene_wait_beat 76
    hb_night 10, 6
    scene_wait_beat 80                  ; outro: morning
    hb_night 11, 3
    scene_call HB_MoonPaler
    scene_wait_beat 84
    hb_night 12, 0
    scene_call HB_MoonFaint
    scene_set HB_NO_REFL, 1
    scene_end

; The colors of ramp entry HB_SKY_CUR.
HB_SkyNow:
    ld a, [wSceneUser + HB_SKY_CUR]
    add a
    add a
    add LOW(HB_SkyRamp)
    ld l, a
    adc HIGH(HB_SkyRamp)
    sub l
    ld h, a
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    push hl
    ld a, SCENE_COL_SKY
    call SceneSetBGColor
    pop hl
    ld a, [hli]
    ld e, a
    ld d, [hl]
    ld a, SCENE_COL_LIGHT
    jp SceneSetBGColor

; The moon pales at dawn (OBJ palette 0) and its reflection with it (1).
MACRO hb_objpal                         ; palette, then 3 x (r, g, b)
    ld a, (\1) * 4 + 1
    ld de, ((\2) >> 3) | (((\3) >> 3) << 5) | (((\4) >> 3) << 10)
    call SceneSetOBJColor
    ld a, (\1) * 4 + 2
    ld de, ((\5) >> 3) | (((\6) >> 3) << 5) | (((\7) >> 3) << 10)
    call SceneSetOBJColor
    ld a, (\1) * 4 + 3
    ld de, ((\8) >> 3) | (((\9) >> 3) << 5) | (((\<10>) >> 3) << 10)
    call SceneSetOBJColor
ENDM
HB_MoonPale:
    hb_objpal HB_P_MOON, 222, 206, 176, 244, 234, 206, 255, 250, 232
    hb_objpal HB_P_REFL, 120, 110, 100, 196, 186, 156, 236, 226, 196
    ret
HB_MoonPaler:
    hb_objpal HB_P_MOON, 230, 214, 190, 242, 232, 214, 252, 246, 234
    hb_objpal HB_P_REFL, 90, 84, 80, 150, 142, 126, 196, 186, 164
    ret
HB_MoonFaint:
    hb_objpal HB_P_MOON, 238, 214, 176, 246, 226, 196, 252, 238, 218
    ret

; --- Update hook -----------------------------------------------------------------

; Every update: when the clock runs, a hit's ripple and glow, the ages of
; the ripples, the sky's fade and the fireflies' flight (one step per song
; frame since the last update, at most HB_MAX_STEPS); then the sprites.
HB_Update:
    ld a, [wSceneFrame + 1]             ; $FFFF: the clock has not started
    inc a
    jr z, .draw

    ld a, [wCombo]                      ; a hit: a ripple, a glow
    ld hl, wSceneUser + HB_COMBO
    cp [hl]
    ld [hl], a
    jr z, .noHit
    and a
    call nz, HB_Hit
.noHit
    ld a, [wSceneDelta]                 ; 0 while paused
    and a
    jr z, .draw
    ld b, a
    call HB_Age
    ld a, [wSceneDelta]
    cp HB_MAX_STEPS
    jr c, .steps
    ld a, HB_MAX_STEPS
.steps
    ld [wSceneUser + HB_STEPS], a
.step
    call HB_Step
    ld hl, wSceneUser + HB_STEPS
    dec [hl]
    jr nz, .step

.draw
    ld a, [wSceneFrame]
    srl a
    srl a
    ld [wSceneUser + HB_TICK], a
    call HB_DrawMoon
    call HB_DrawRipples
    jp HB_DrawFlies

; A hit: every firefly glows, and the next ripple starts at a random spot.
HB_Hit:
    ld a, HB_GLOW_FRAMES
    ld [wSceneUser + HB_GLOW], a
    ld hl, wSceneUser + HB_RIP_NEXT
    ld a, [hl]
    xor 1
    ld [hl], a
    ld hl, wSceneUser + HB_RIPS
    jr z, .slot
    ld hl, wSceneUser + HB_RIPS + R_SIZE
.slot
    ld [hl], 1                          ; R_AGE
    inc hl
    push hl
    call SceneRand
    pop hl
    ld b, a
    and 15
    ld c, a
    ld a, b
    swap a
    and 7
    add c
    add HB_RIP_X0
    ld [hli], a                         ; R_X
    ld a, b
    rrca
    and 7
    add HB_RIP_Y0
    ld [hl], a                          ; R_Y
    ret

; b = frames since the last update: the glow and the ripples grow older,
; the sky takes a step toward its target every HB_SKY_FRAMES.
HB_Age:
    ld hl, wSceneUser + HB_GLOW
    ld a, [hl]
    sub b
    jr nc, .glow
    xor a
.glow
    ld [hl], a
    ld hl, wSceneUser + HB_RIPS
    ld c, HB_RIPPLES
.ripple
    ld a, [hl]                          ; R_AGE
    and a
    jr z, .nextRipple
    add b
    jr c, .gone
    cp HB_RIP_LIFE
    jr c, .older
.gone
    xor a
.older
    ld [hl], a
.nextRipple
    ld a, l
    add R_SIZE
    ld l, a
    dec c
    jr nz, .ripple

    ld a, [wSceneUser + HB_SKY_CUR]
    ld c, a
    ld a, [wSceneUser + HB_SKY_TGT]
    cp c
    ret z
    ld hl, wSceneUser + HB_SKY_WAIT
    ld a, [hl]
    sub b
    jr z, .skyStep
    jr c, .skyStep
    ld [hl], a
    ret
.skyStep
    ld [hl], HB_SKY_FRAMES
    ld a, [wSceneUser + HB_SKY_TGT]
    cp c
    jr c, .back
    inc c
    jr .sky
.back
    dec c
.sky
    ld a, c
    ld [wSceneUser + HB_SKY_CUR], a
    jp HB_SkyNow
ASSERT HIGH(wSceneUser + HB_RIPS) == HIGH(wSceneUser + HB_RIPS + HB_RIPPLES * R_SIZE)

; One frame of flight for every firefly the script wants: one of them may
; turn (a new random speed and heading); each drifts, and turns back at the
; edges of its area. One that has never flown is born low over the water.
HB_Step:
    call SceneRand
    and HB_TURN_ODDS
    ld [wSceneUser + HB_TURN], a
    ld e, a                             ; e = the firefly that turns
    xor a
    ld [wSceneUser + HB_INDEX], a
    ld hl, wSceneUser + HB_FLYS
.fly
    ld a, [wSceneUser + HB_COUNT]
    ld b, a
    ld a, [wSceneUser + HB_INDEX]
    cp b
    ret nc                              ; the rest are not wanted now
    push hl
    inc hl
    ld a, [hl]                          ; F_X
    dec hl
    and a
    jr nz, .alive
    call HB_Born
    jr .next
.alive
    ld a, [wSceneUser + HB_INDEX]
    cp e
    call z, HB_Turn
    ; x += vx, y += vy (8.8, signed speeds)
    ld bc, F_VX
    add hl, bc
    ld a, [hli]                         ; F_VX
    ld c, a
    ld b, [hl]                          ; F_VY
    ld de, -(F_VY)
    add hl, de                          ; hl = F_XSUB
    ld a, c
    call HB_Move                        ; x
    ld a, [hl]                          ; F_X
    cp HB_FX_MIN
    jr c, .xBack
    cp HB_FX_MAX + 1
    jr c, .xOk
    ld a, HB_FX_MAX
    jr .xTurn
.xBack
    ld a, HB_FX_MIN
.xTurn
    ld [hli], a
    inc hl
    inc hl                              ; F_VX
    xor a
    sub [hl]
    ld [hl], a                          ; turn back
    dec hl
    dec hl                              ; F_YSUB
    jr .y
.xOk
    inc hl                              ; F_YSUB
.y
    ld a, b
    call HB_Move                        ; y
    ld a, [hl]                          ; F_Y
    cp HB_FY_MIN
    jr c, .yBack
    cp HB_FY_MAX + 1
    jr c, .next
    ld a, HB_FY_MAX
    jr .yTurn
.yBack
    ld a, HB_FY_MIN
.yTurn
    ld [hli], a
    inc hl                              ; F_VY
    xor a
    sub [hl]
    ld [hl], a
.next
    pop hl
    ld bc, F_SIZE
    add hl, bc
    ld a, [wSceneUser + HB_INDEX]
    inc a
    ld [wSceneUser + HB_INDEX], a
    ld a, [wSceneUser + HB_TURN]
    ld e, a
    ld a, [wSceneUser + HB_INDEX]
    cp HB_FLIES
    jr nz, .fly
    ret

; hl = the 8.8 coordinate (sub, whole), a = signed speed: adds it.
; -> hl on the whole byte. Keeps b, e.
HB_Move:
    ld c, a
    add a                               ; carry = the sign
    sbc a
    ld d, a                             ; d = 0 or $FF
    ld a, [hl]
    add c
    ld [hli], a
    ld a, [hl]
    adc d
    ld [hl], a
    ret

; hl = firefly: a new random speed and heading (up to 1/8 px a frame).
; Keeps hl, e.
HB_Turn:
    push de
    push hl
    call SceneRand
    and 63
    sub 32
    pop hl
    push hl
    ld bc, F_VX
    add hl, bc
    ld [hl], a                          ; F_VX: -32..31
    push hl
    call SceneRand
    pop hl
    and 31
    sub 17                              ; F_VY: -17..14, hovering, rising a little
    inc hl
    ld [hl], a
    pop hl
    pop de
    ret

; hl = firefly: born low over the water, at a random x, speed and phase.
HB_Born:
    push hl
    call SceneRand
    pop hl
    ld b, a
    and 31
    ld c, a
    ld a, b
    swap a
    and 15
    add c
    add HB_FX_MIN + 4
    inc hl
    ld [hli], a                         ; F_X
    inc hl
    ld a, b
    and 7
    add HB_FY_MAX - 12
    ld [hli], a                         ; F_Y
    dec hl
    dec hl
    dec hl
    dec hl                              ; F_XSUB
    call HB_Turn
    push hl
    call SceneRand
    pop hl
    ld bc, F_PHASE
    add hl, bc
    ld [hl], a
    ret

; --- Sprites ---------------------------------------------------------------------

; The moon, where it is at this beat, and its reflection under it.
HB_DrawMoon:
    ld a, [wScenePhase + 3]             ; beat count: negative in the lead-in
    bit 7, a
    jr z, .beat
    xor a
.beat
    cp HB_MOON_BEATS
    jr c, .path
    ld a, HB_MOON_BEATS - 1
.path
    and $FE                             ; 2 bytes an entry, one entry per 2 beats
    add LOW(HB_MoonPath)
    ld l, a
    adc HIGH(HB_MoonPath)
    sub l
    ld h, a
    ld a, [hli]
    ld [wSceneUser + HB_MOON_X], a
    add HB_BOX_X
    ld c, a
    ld a, [hl]
    add HB_BOX_Y
    ld b, a
    ld hl, HB_MoonMeta
    ld a, HB_S_MOON
    call SceneDrawMetasprite

    ld hl, wShadowOAM + HB_S_REFL * 4
    ld a, [wSceneUser + HB_NO_REFL]
    and a
    jr z, .reflect
    xor a
    ld [hli], a                         ; hidden
    inc hl
    inc hl
    inc hl
    ld [hl], a
    ret
.reflect
    ld a, [wSceneUser + HB_TICK]
    ld e, a
    ld d, HB_REFL_Y0 + HB_BOX_Y + OAM_Y_OFS
    call .sprite
    ld a, e
    add 3
    ld e, a
    ld d, HB_REFL_Y1 + HB_BOX_Y + OAM_Y_OFS
.sprite                                 ; d = OAM y, e = tick: wobbles and shimmers
    ld a, d
    ld [hli], a
    ld a, e
    and 7
    add LOW(HB_Wobble)
    ld c, a
    adc HIGH(HB_Wobble)
    sub c
    ld b, a
    ld a, [bc]
    ld b, a
    ld a, [wSceneUser + HB_MOON_X]
    add b
    add HB_REFL_DX + HB_BOX_X + OAM_X_OFS
    ld [hli], a
    ld a, e
    rrca
    rrca
    and 1
    add SCENE_FIRST_TILE + HB_T_REFL
    ld [hli], a
    ld a, OAM_BEHIND | SCENE_ATTR_BANK1 | HB_P_REFL
    ld [hli], a
    ret

HB_Wobble:                              ; px, one step every 4 frames
    db 0, 1, 1, 0, 0, -1, -1, 0

; The ripples: a small ring, then a large one (two sprites, the right half
; flipped) that fades; behind the water's shimmer, the lantern and the reeds.
HB_DrawRipples:
    ld de, wSceneUser + HB_RIPS
    ld hl, wShadowOAM + HB_S_RIPPLE * 4
    ld c, HB_RIPPLES
.ripple
    ld a, [de]                          ; R_AGE
    and a
    jr z, .hide
    cp HB_RIP_SMALL
    jr nc, .large
    inc de
    ld a, [de]                          ; R_X
    dec de
    sub 4
    ld b, a                             ; b = left edge
    ld a, HB_T_RIPPLE
    call .half
    xor a                               ; the second sprite: hidden
    ld [hli], a
    inc hl
    inc hl
    inc hl
    jr .next
.large
    inc de
    ld a, [de]                          ; R_X
    dec de
    sub 8
    ld b, a
    ld a, HB_T_RIPPLE + 1
    call .half
    ld a, b
    add 8
    ld b, a
    ld a, HB_T_RIPPLE + 1
    call .half
    dec hl
    set 5, [hl]                         ; X flip
    inc hl
.next
    inc de
    inc de
    inc de
    dec c
    jr nz, .ripple
    ret
.hide
    xor a
    ld [hli], a
    inc hl
    inc hl
    inc hl
    ld [hli], a
    inc hl
    inc hl
    inc hl
    jr .next

; de = ripple, b = left edge (box), a = scene tile: one sprite at hl.
.half
    push af
    inc de
    inc de
    ld a, [de]                          ; R_Y
    dec de
    dec de
    add HB_BOX_Y + OAM_Y_OFS - 4
    ld [hli], a
    ld a, b
    add HB_BOX_X + OAM_X_OFS
    ld [hli], a
    pop af
    add SCENE_FIRST_TILE
    ld [hli], a
    ld a, [de]                          ; R_AGE
    cp HB_RIP_FADE
    ld a, OAM_BEHIND | SCENE_ATTR_BANK1 | HB_P_RIPPLE
    jr c, .attr
    ld a, OAM_BEHIND | SCENE_ATTR_BANK1 | HB_P_RIP_DIM
.attr
    ld [hli], a
    ret

; The fireflies the script wants, blinking each at its own phase (all bright
; during a hit's glow); the others are hidden.
HB_DrawFlies:
    ld hl, wSceneUser + HB_FLYS
    ld de, wShadowOAM + HB_S_FLY * 4
    xor a
    ld [wSceneUser + HB_INDEX], a
.fly
    ld a, [wSceneUser + HB_COUNT]
    ld b, a
    ld a, [wSceneUser + HB_INDEX]
    cp b
    jr nc, .hide
    push hl
    inc hl
    ld a, [hli]                         ; F_X
    and a
    jr z, .hidePop
    ld c, a                             ; c = x
    inc hl
    ld a, [hli]                         ; F_Y
    ld b, a                             ; b = y
    inc hl
    inc hl
    ld a, [wSceneUser + HB_GLOW]
    and a
    ld a, 2
    jr nz, .level
    ld a, [wSceneUser + HB_TICK]
    add [hl]                            ; F_PHASE
    and 31
    add LOW(HB_Blink)
    ld l, a
    adc HIGH(HB_Blink)
    sub l
    ld h, a
    ld a, [hl]
.level
    and a
    jr z, .hidePop
    ld l, a                             ; l = 1 dim, 2 bright
    ld a, b
    add HB_BOX_Y + OAM_Y_OFS - 4
    ld [de], a
    inc e
    ld a, c
    add HB_BOX_X + OAM_X_OFS - 3
    ld [de], a
    inc e
    ld a, l
    dec a
    jr z, .dim
    ld a, SCENE_FIRST_TILE + HB_T_FLY
    ld [de], a
    inc e
    ld a, SCENE_ATTR_BANK1 | HB_P_FLY
    jr .attr
.dim
    ld a, SCENE_FIRST_TILE + HB_T_FLY + 1
    ld [de], a
    inc e
    ld a, SCENE_ATTR_BANK1 | HB_P_FLY_DIM
.attr
    ld [de], a
    inc e
    pop hl
    jr .next
.hidePop
    pop hl
.hide
    xor a
    ld [de], a                          ; OAM y 0: hidden
    ld a, e
    add 4
    ld e, a
.next
    ld bc, F_SIZE
    add hl, bc
    ld a, [wSceneUser + HB_INDEX]
    inc a
    ld [wSceneUser + HB_INDEX], a
    cp HB_FLIES
    jr nz, .fly
    ret

HB_Blink:                               ; 0 dark, 1 dim, 2 bright; 4 frames a step
    db 0, 0, 1, 1, 2, 2, 2, 2, 2, 2, 1, 1, 0, 0, 0, 0
    db 0, 1, 2, 2, 2, 1, 1, 2, 2, 2, 1, 0, 0, 0, 0, 0

HB_MoonMeta:
    db 4
    db 0, 0, HB_T_MOON + 0, HB_P_MOON
    db 0, 8, HB_T_MOON + 1, HB_P_MOON
    db 8, 0, HB_T_MOON + 2, HB_P_MOON
    db 8, 8, HB_T_MOON + 3, HB_P_MOON

; The moon's path, its sprite's (x, y) in the box every 2 beats: it rises
; from the right (dusk) to its highest at beat 52, then sinks to the left.
HB_MoonPath:
FOR HB_I, 0, 26
    db 50 - (16 * HB_I) / 26, 10 - (10 * HB_I) / 26
ENDR
FOR HB_I, 0, 19
    db 34 - (10 * HB_I) / 18, (6 * HB_I) / 18
ENDR
ASSERT @ - HB_MoonPath == HB_MOON_BEATS  ; 2 bytes an entry = 1 per beat

HB_RippleDimPal:                        ; OBJ palette 5: a ripple fading
    hb_dw_rgb 0, 0, 0
    hb_dw_rgb 30, 34, 64
    hb_dw_rgb 56, 62, 104
    hb_dw_rgb 90, 98, 146

; --- Art (songs/scenes/hotarubi/*.png, converted by tools/scenegfx.py) -----------
HB_BoxMap:    INCBIN "{SONG_GFX_DIR}/box.map"
HB_BoxAttr:   INCBIN "{SONG_GFX_DIR}/box.attr"
HB_BoxPal:    INCBIN "{SONG_GFX_DIR}/box.pal"
HB_SpritePal: INCBIN "{SONG_GFX_DIR}/sprites.pal"
    scene_align_tiles
HB_BoxTiles:    INCBIN "{SONG_GFX_DIR}/box.2bpp"
    scene_align_tiles
HB_SpriteTiles: INCBIN "{SONG_GFX_DIR}/sprites.2bpp"
