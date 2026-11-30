; Scene for Ikazuchi (songs/ikazuchi.py, 196 BPM, 56 bars).
; songc INCLUDEs this file inside the song's section and puts
; Ikazuchi_Scene and Ikazuchi_SceneDef in the header.
; 1 beat = 18.28 frames.
;
; A custom scene (docs/custom-scenes.md): a thunderstorm over a castle keep
; on its stone wall, with a moat, a torii on the far bank and a festival
; rope of paper lanterns (songs/scenes/ikazuchi/make_art.py draws the art).
; Rain falls across the picture; lightning strikes on the sections'
; downbeats and, by chance, on hits (the sky flashes with it); every hit
; blows a gust that swings the lanterns and slants the rain. Raijin's drum,
; a taiko head with a mitsudomoe, beats in the clouds whenever the taiko
; leads: it turns half a turn on every beat and glows on the beat. The
; script sets the sky's color, the rain and the lightning, section by
; section:
;   beats   0-16   intro        a dark slate sky, a drizzle, the drum
;   beats  16-48   riff         a strike: the storm breaks, purple sky
;   beats  48-80   verse        steel blue, lighter rain, few strikes
;   beats  80-96   pre-chorus   red-purple, the rain thickens
;   beats  96-128  chorus       a strike, violet, a downpour, the drum,
;                               lightning on most hits
;   beats 128-144  guitar       dark crimson, red lightning on every hit
;   beats 144-160  break        an indigo night, no rain, the drum alone
;   beats 160-176  pre-chorus   red-purple, the rain comes back
;   beats 176-208  last chorus  a strike, magenta, a downpour, the drum
;   beats 208-220  outro        purple, strikes on the downbeats
;   beat  220      end          a last strike; the rain stops, dark sky
;
; Scene tiles: 0-28 box, 30-33 drum, 34 lantern, 35-36 rain, 37-39 bolt.
; OAM slots: 0-3 drum, 4-6 bolt, 7-9 lanterns, 10-21 rain.

INCLUDE "src/scene/scene.inc"
INCLUDE "{SONG_GFX_DIR}/gfx.inc"

; scene tiles
DEF IK_T_DRUM    EQU 30                 ; 4 tiles: top left, top right, bottom left, bottom right
DEF IK_T_LANTERN EQU 34
DEF IK_T_RAIN    EQU 35                 ; + 0 long, + 1 short
DEF IK_T_BOLT    EQU 37                 ; 3 tiles, top to bottom
ASSERT SCENEGFX_BOX_TILES <= IK_T_DRUM, "the box has too many tiles"

; tiles of songs/scenes/ikazuchi/sprites.png
DEF SH_DRUM    EQU 0
DEF SH_LANTERN EQU 4
DEF SH_RAIN    EQU 5
DEF SH_BOLT    EQU 7

; OBJ palettes
DEF IK_P_RAIN    EQU 0
DEF IK_P_LANTERN EQU 1
DEF IK_P_BOLT    EQU 2
DEF IK_P_DRUM    EQU 3                  ; + 1: the drum glowing on the beat

; OAM slots
DEF IK_S_DRUM    EQU 0
DEF IK_S_BOLT    EQU 4
DEF IK_S_LANTERN EQU 7
DEF IK_S_RAIN    EQU 10
DEF IK_LANTERNS  EQU 3
DEF IK_MAX       EQU 12                 ; raindrops

DEF OAM_Y_OFS EQU 16                    ; OAM coordinates = screen + these
DEF OAM_X_OFS EQU 8
DEF IK_XFLIP   EQU $20                  ; OAM attributes
DEF IK_YFLIP   EQU $40

; screen positions (the box is at x 88, y 16)
DEF IK_BOX_X  EQU 88
DEF IK_BOX_Y  EQU 16
DEF IK_DRUM_X EQU IK_BOX_X + 6
DEF IK_DRUM_Y EQU IK_BOX_Y + 2
DEF IK_BOLT_Y EQU IK_BOX_Y + 11         ; just under the clouds

; Raindrops live in box pixels (their tile's top left): born at y
; IK_RAIN_TOP (or anywhere above IK_RAIN_TOP + 31 the first time), gone at
; IK_RAIN_BOTTOM or left of IK_RAIN_LEFT; drawn left of IK_RAIN_RIGHT only
; (the wind blows them in from the right edge). The streak is in tile
; columns 3-6 and rows 0-4, so these keep it inside the frame.
DEF IK_RAIN_TOP    EQU 8
DEF IK_RAIN_BOTTOM EQU 45
DEF IK_RAIN_LEFT   EQU 1
DEF IK_RAIN_RIGHT  EQU 62
DEF IK_BORN_CHANCE EQU 64               ; a waiting drop is born with 64/256 a frame
DEF IK_MAX_STEPS   EQU 4                ; frames of motion per update at most

DEF IK_GUST_FRAMES EQU 12               ; a hit's gust
DEF IK_BOLT_FRAMES EQU 9                ; a strike: the bolt flickers this long
DEF IK_FLASH_END   EQU 6                ; the sky is back when the bolt's time drops below this
DEF IK_COOLDOWN    EQU 30               ; frames from one strike on a hit to the next (< 2 a second)

; wSceneUser
RSSET 0
DEF IK_COUNT  RB 1                      ; raindrops the script wants (0-12)
DEF IK_VY     RB 1                      ; fall speed, px a frame (odd drops 1 more)
DEF IK_WIND   RB 1                      ; leftward drift, px a frame (a gust adds 1)
DEF IK_GUST   RB 1                      ; frames left of a gust
DEF IK_COMBO  RB 1                      ; wCombo seen last
DEF IK_STEPS  RB 1                      ; frames of motion left in this update
DEF IK_STRIKE RB 1                      ; chance (/256) that a hit strikes lightning
DEF IK_COOL   RB 1                      ; frames until a hit may strike again
DEF IK_BOLT   RB 1                      ; frames left of the bolt (0 = none)
DEF IK_BOLTX  RB 1                      ; its x (box px)
DEF IK_BOLTA  RB 1                      ; its attributes (X flip)
DEF IK_FLASH  RB 1                      ; 1 = the sky is flashed
DEF IK_SKY    RB 2                      ; the section's sky color (RGB555)
DEF IK_DRUM   RB 1                      ; 1 = Raijin's drum is shown
DEF IK_INDEX  RB 1                      ; drop being moved
DEF IK_TICK   RB 1                      ; (song frame / 8) mod 16, for the lanterns
DEF IK_DROPS  RB IK_MAX * 2             ; per drop: y (0 = waiting to be born), x
ASSERT _RS <= SCENE_USER_SIZE

; colors (RGB555)
DEF RGB_IK_INTRO  EQU $28A5             ; dark slate
DEF RGB_IK_STORM  EQU $4109             ; purple (the box's own)
DEF RGB_IK_VERSE  EQU $3505             ; steel blue
DEF RGB_IK_PRE    EQU $38CC             ; red-purple
DEF RGB_IK_CHORUS EQU $552E             ; violet
DEF RGB_IK_GUITAR EQU $1C8D             ; dark crimson
DEF RGB_IK_BREAK  EQU $2C84             ; indigo night
DEF RGB_IK_LAST   EQU $4CF1             ; magenta
DEF RGB_IK_END    EQU $1C63
DEF RGB_IK_FLASH  EQU $7B19             ; pale lavender: lightning
DEF RGB_IK_RED_1  EQU $219F             ; red lightning (OBJ palette 2) for the guitar
DEF RGB_IK_RED_2  EQU $3B3F
DEF RGB_IK_RED_3  EQU $5F7F

Ikazuchi_SceneDef:
    scene_def_show   0                  ; no default components
    scene_def_tiles  IK_BoxTiles, 0, SCENEGFX_BOX_TILES
    scene_def_tiles  IK_SpriteTiles + SH_DRUM * 16, IK_T_DRUM, 4
    scene_def_tiles  IK_SpriteTiles + SH_LANTERN * 16, IK_T_LANTERN, 1
    scene_def_tiles  IK_SpriteTiles + SH_RAIN * 16, IK_T_RAIN, 2
    scene_def_tiles  IK_SpriteTiles + SH_BOLT * 16, IK_T_BOLT, 3
    scene_def_box    IK_BoxMap, IK_BoxAttr
    scene_def_bgpal  IK_BoxPal
    scene_def_objpal IK_SpritePal, 0, SCENEGFX_SPRITES_PALS
    scene_def_objpal IK_DrumGlowPal, IK_P_DRUM + 1, 1
    scene_def_update IK_Update
    scene_def_end

; --- Script ----------------------------------------------------------------------

; The rain: how many drops (\1, 0-12), how fast they fall (\2, px a frame)
; and how windy it is (\3, px a frame); the chance (\4, 0-255) that a hit
; strikes lightning.
MACRO ik_storm
    ASSERT (\1) <= IK_MAX
    scene_set IK_COUNT, \1
    scene_set IK_VY, \2
    scene_set IK_WIND, \3
    scene_set IK_STRIKE, \4
ENDM

Ikazuchi_Scene:
    scene_default                       ; the definition's colors
    scene_call IK_SkyIntro
    scene_set IK_DRUM, 1                ; the taiko intro
    ik_storm 3, 1, 0, 0
    scene_wait_beat 16                  ; riff: the storm breaks
    scene_call IK_SkyStorm
    scene_call IK_Strike
    scene_set IK_DRUM, 0
    ik_storm 8, 2, 1, 40
    scene_wait_beat 32
    scene_call IK_Strike
    ik_storm 10, 2, 1, 48
    scene_wait_beat 48                  ; verse
    scene_call IK_SkyVerse
    ik_storm 6, 2, 0, 24
    scene_wait_beat 76                  ; the UP-tap lift
    scene_call IK_Strike
    scene_wait_beat 80                  ; pre-chorus
    scene_call IK_SkyPre
    ik_storm 10, 3, 1, 64
    scene_wait_beat 96                  ; chorus
    scene_call IK_SkyChorus
    scene_call IK_Strike
    scene_set IK_DRUM, 1
    ik_storm 12, 3, 2, 160
    scene_wait_beat 112
    scene_call IK_Strike
    scene_wait_beat 128                 ; guitar: red lightning
    scene_call IK_SkyGuitar
    scene_call IK_BoltRed
    scene_call IK_Strike
    scene_set IK_DRUM, 0
    ik_storm 12, 3, 2, 255
    scene_wait_beat 144                 ; break: the rain stops, the drum alone
    scene_default                       ; white lightning again
    scene_call IK_SkyBreak
    scene_set IK_DRUM, 1
    ik_storm 0, 3, 0, 0
    scene_wait_beat 160                 ; pre-chorus
    scene_call IK_SkyPre
    scene_set IK_DRUM, 0
    ik_storm 8, 3, 1, 64
    scene_wait_beat 176                 ; last chorus
    scene_call IK_SkyLast
    scene_call IK_Strike
    scene_set IK_DRUM, 1
    ik_storm 12, 3, 2, 200
    scene_wait_beat 192
    scene_call IK_Strike
    scene_wait_beat 208                 ; outro
    scene_call IK_SkyStorm
    scene_call IK_Strike
    ik_storm 10, 2, 1, 0
    scene_wait_beat 212
    scene_call IK_Strike
    scene_wait_beat 216
    scene_call IK_Strike
    scene_wait_beat 220                 ; the end
    scene_call IK_SkyEnd
    scene_call IK_Strike
    ik_storm 0, 2, 0, 0
    scene_end

; Sky colors (box color 2): the section's color, kept for after a flash.
MACRO ik_sky
\1:
    ld de, \2
    jr IK_SetSkyDE
ENDM
    ik_sky IK_SkyIntro, RGB_IK_INTRO
    ik_sky IK_SkyStorm, RGB_IK_STORM
    ik_sky IK_SkyVerse, RGB_IK_VERSE
    ik_sky IK_SkyPre, RGB_IK_PRE
    ik_sky IK_SkyChorus, RGB_IK_CHORUS
    ik_sky IK_SkyGuitar, RGB_IK_GUITAR
    ik_sky IK_SkyBreak, RGB_IK_BREAK
    ik_sky IK_SkyLast, RGB_IK_LAST
    ik_sky IK_SkyEnd, RGB_IK_END

; de = the section's sky color: kept, and shown unless the sky is flashed.
IK_SetSkyDE:
    ld hl, wSceneUser + IK_SKY
    ld [hl], e
    inc hl
    ld [hl], d
    ld a, [wSceneUser + IK_FLASH]
    and a
    ret nz                              ; shown when the flash ends
    ld a, SCENE_COL_SKY
    jp SceneSetBGColor

; The section's sky again (after a flash).
IK_RestoreSky:
    ld hl, wSceneUser + IK_SKY
    ld e, [hl]
    inc hl
    ld d, [hl]
    ld a, SCENE_COL_SKY
    jp SceneSetBGColor

IK_BoltRed:
    ld a, IK_P_BOLT * 4 + 1
    ld de, RGB_IK_RED_1
    call SceneSetOBJColor
    ld a, IK_P_BOLT * 4 + 2
    ld de, RGB_IK_RED_2
    call SceneSetOBJColor
    ld a, IK_P_BOLT * 4 + 3
    ld de, RGB_IK_RED_3
    jp SceneSetOBJColor

; Lightning: a bolt at a random x (left of the keep's middle), flipped at
; random, and the sky flashes.
IK_Strike:
    ld a, IK_BOLT_FRAMES
    ld [wSceneUser + IK_BOLT], a
    call SceneRand
    ld b, a
    rrca
    rrca
    and 31
    add 4                               ; x 4-35 (the core at x + 1-6)
    ld [wSceneUser + IK_BOLTX], a
    ld a, b
    and IK_XFLIP
    ld [wSceneUser + IK_BOLTA], a
    ld a, 1
    ld [wSceneUser + IK_FLASH], a
    ld a, SCENE_COL_SKY
    ld de, RGB_IK_FLASH
    jp SceneSetBGColor

; --- Update hook -----------------------------------------------------------------

; Every update: when the clock runs, a gust (and maybe lightning) on a hit
; and the motion (one step per song frame since the last update); then the
; sprites.
IK_Update:
    ld a, [wSceneFrame + 1]             ; $FFFF: the clock has not started
    inc a
    jr z, .draw

    ld a, [wCombo]                      ; a hit: a gust, maybe lightning
    ld hl, wSceneUser + IK_COMBO
    cp [hl]
    ld [hl], a
    jr z, .noHit
    and a
    jr z, .noHit
    ld a, IK_GUST_FRAMES
    ld [wSceneUser + IK_GUST], a
    ld a, [wSceneUser + IK_COOL]
    and a
    jr nz, .noHit
    call SceneRand
    ld b, a
    ld a, [wSceneUser + IK_STRIKE]
    cp b                                ; carry: rand > chance
    jr c, .noHit
    jr z, .noHit                        ; chance 0: never
    ld a, IK_COOLDOWN
    ld [wSceneUser + IK_COOL], a
    call IK_Strike
.noHit
    ld a, [wSceneDelta]                 ; 0 while paused
    and a
    jr z, .draw
    cp IK_MAX_STEPS
    jr c, .steps
    ld a, IK_MAX_STEPS
.steps
    ld [wSceneUser + IK_STEPS], a
.step
    call IK_Step
    ld hl, wSceneUser + IK_STEPS
    dec [hl]
    jr nz, .step

.draw
    call IK_DrawDrum
    call IK_DrawBolt
    call IK_DrawLanterns
    jp IK_DrawRain

; One frame of motion: the timers (cooldown, bolt, flash, gust), then every
; raindrop: it falls and drifts left with the wind; a drop that leaves the
; picture is born again at the top (or waits, when the script wants fewer
; drops now). A waiting drop is born at random, anywhere in the upper part.
IK_Step:
    ld hl, wSceneUser + IK_COOL
    ld a, [hl]
    and a
    jr z, .cool
    dec [hl]
.cool
    ld hl, wSceneUser + IK_GUST
    ld a, [hl]
    and a
    jr z, .calm
    dec [hl]
.calm
    ld hl, wSceneUser + IK_BOLT
    ld a, [hl]
    and a
    jr z, .rain
    dec [hl]
    ld a, [hl]
    cp IK_FLASH_END
    jr nc, .rain
    ld a, [wSceneUser + IK_FLASH]       ; the flash is over
    and a
    jr z, .rain
    xor a
    ld [wSceneUser + IK_FLASH], a
    call IK_RestoreSky

.rain
    ld a, [wSceneUser + IK_GUST]
    and a
    ld a, [wSceneUser + IK_WIND]
    jr z, .wind
    inc a
.wind
    ld c, a                             ; c = wind
    xor a
    ld [wSceneUser + IK_INDEX], a
    ld hl, wSceneUser + IK_DROPS
.drop
    ld a, [hl]                          ; y
    and a
    jr z, .waiting
    ld b, a
    ld a, [wSceneUser + IK_INDEX]
    and 1
    ld e, a
    ld a, [wSceneUser + IK_VY]
    add e
    add b
    cp IK_RAIN_BOTTOM
    jr nc, .gone
    ld [hli], a
    ld a, [hl]                          ; x
    sub c
    jr c, .goneX
    cp IK_RAIN_LEFT
    jr c, .goneX
    ld [hli], a
.next
    ld a, [wSceneUser + IK_INDEX]
    inc a
    ld [wSceneUser + IK_INDEX], a
    cp IK_MAX
    jr nz, .drop
    ret

.goneX
    dec hl                              ; back to y
.gone                                   ; born again at the top, or wait
    call .wanted
    jr c, .top
    xor a
    ld [hli], a                         ; y = 0: waiting
    inc hl
    jr .next
.top
    ld a, IK_RAIN_TOP
    ld [hli], a
    call IK_RandX
    ld [hli], a
    jr .next
.waiting
    call .wanted
    jr nc, .skip
    push bc
    call SceneRand
    pop bc
    cp IK_BORN_CHANCE
    jr nc, .skip
    push bc
    call SceneRand
    pop bc
    rrca
    rrca
    rrca
    and 31
    add IK_RAIN_TOP                     ; anywhere in the upper part
    ld [hli], a
    call IK_RandX
    ld [hli], a
    jr .next
.skip
    inc hl
    inc hl
    jr .next

; carry = this drop is one of the IK_COUNT the script wants (keeps hl, c)
.wanted
    ld a, [wSceneUser + IK_COUNT]
    ld b, a
    ld a, [wSceneUser + IK_INDEX]
    cp b
    ret

; -> a = a random x for a new drop, IK_RAIN_LEFT + 1 to IK_RAIN_RIGHT - 1
; (keeps hl, c)
IK_RandX:
    push bc
    call SceneRand
    pop bc
    rrca
    rrca
    and 63
    add IK_RAIN_LEFT + 1
    cp IK_RAIN_RIGHT
    ret c
    sub 40
    ret

; Raijin's drum: half a turn on every beat (the tiles swapped and both
; flips), glowing for the first quarter of the beat.
IK_DrawDrum:
    ld a, [wSceneUser + IK_DRUM]
    and a
    jr nz, .shown
    ld a, IK_S_DRUM
    ld b, 4
    jp SceneHideSlots
.shown
    ld a, [wScenePhase + 3]             ; the beat: which half turn
    and 1
    add a
    ld b, a
    ld a, [wScenePhase + 2]             ; the first quarter of the beat: glow
    cp 64
    ld a, b
    adc 0                               ; + 1 when glowing (carry)
    add a
    add LOW(IK_DrumMetas)
    ld l, a
    adc HIGH(IK_DrumMetas)
    sub l
    ld h, a
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld b, IK_DRUM_Y
    ld c, IK_DRUM_X
    ld a, IK_S_DRUM
    jp SceneDrawMetasprite

; The bolt: 3 sprites under the clouds, flickering (off at 5 and below 3
; frames left).
IK_DrawBolt:
    ld a, [wSceneUser + IK_BOLT]
    cp 5
    jr z, .hide
    cp 3
    jr c, .hide
    ld a, [wSceneUser + IK_BOLTX]
    add IK_BOX_X + OAM_X_OFS
    ld c, a
    ld a, [wSceneUser + IK_BOLTA]
    or IK_P_BOLT | SCENE_ATTR_BANK1
    ld d, a
    ld hl, wShadowOAM + IK_S_BOLT * 4
    ld b, IK_BOLT_Y + OAM_Y_OFS
    ld e, SCENE_FIRST_TILE + IK_T_BOLT
REPT 3
    ld a, b
    ld [hli], a
    add 8
    ld b, a
    ld a, c
    ld [hli], a
    ld a, e
    ld [hli], a
    inc e
    ld a, d
    ld [hli], a
ENDR
    ret
.hide
    ld a, IK_S_BOLT
    ld b, 3
    jp SceneHideSlots

; The lanterns hang from the rope and sway, each in its own phase, wider
; during a gust.
IK_DrawLanterns:
    ld a, [wSceneFrame]
    rrca
    rrca
    rrca
    and 15
    ld [wSceneUser + IK_TICK], a        ; a sway step every 8 frames
    ld de, wShadowOAM + IK_S_LANTERN * 4
    ld hl, IK_LanternPos
    ld b, 0                             ; b = lantern
.lantern
    ld a, [hli]                         ; y
    add IK_BOX_Y + OAM_Y_OFS
    ld [de], a
    inc e
    ld c, [hl]                          ; c = x
    inc hl
    push hl
    ld a, b                             ; sway step + 5 * lantern
    add a
    add a
    add b
    ld hl, wSceneUser + IK_TICK
    add [hl]
    and 15
    ld l, a
    ld a, [wSceneUser + IK_GUST]
    and a
    ld a, l
    ld hl, IK_Sway
    jr z, .calm
    ld hl, IK_SwayGust
.calm
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl]
    add c
    add IK_BOX_X + OAM_X_OFS
    ld [de], a
    inc e
    ld a, SCENE_FIRST_TILE + IK_T_LANTERN
    ld [de], a
    inc e
    ld a, IK_P_LANTERN | SCENE_ATTR_BANK1
    ld [de], a
    inc e
    pop hl
    inc b
    ld a, b
    cp IK_LANTERNS
    jr nz, .lantern
    ret

; The raindrops' sprites: odd drops are the short streak; waiting drops and
; drops right of IK_RAIN_RIGHT are hidden.
IK_DrawRain:
    ld hl, wSceneUser + IK_DROPS
    ld de, wShadowOAM + IK_S_RAIN * 4
    ld b, 0                             ; b = drop
.drop
    ld a, [hli]                         ; y
    and a
    jr z, .hide
    add IK_BOX_Y + OAM_Y_OFS
    ld c, a
    ld a, [hl]                          ; x
    cp IK_RAIN_RIGHT
    jr nc, .hide
    add IK_BOX_X + OAM_X_OFS
    push af
    ld a, c
    ld [de], a                          ; OAM y
    inc e
    pop af
    ld [de], a                          ; OAM x
    inc e
    ld a, b
    and 1
    add SCENE_FIRST_TILE + IK_T_RAIN
    ld [de], a
    inc e
    ld a, IK_P_RAIN | SCENE_ATTR_BANK1
    ld [de], a
    inc e
    jr .next
.hide
    xor a
    ld [de], a                          ; OAM y 0: hidden
    inc e
    inc e
    inc e
    inc e
.next
    inc hl
    inc b
    ld a, b
    cp IK_MAX
    jr nz, .drop
    ret

; Lantern positions (box px, the sprite's top left): hanging from the rope
; at x 9, 17 and 25 (make_art.py's rope_y + 1).
IK_LanternPos:                          ; y, x
    db 22, 5
    db 26, 13
    db 28, 21

; px, one step every 8 frames
IK_Sway:
    db 0, 0, 1, 1, 1, 1, 0, 0, 0, 0, -1, -1, -1, -1, 0, 0
IK_SwayGust:
    db 0, 1, 2, 2, 2, 1, 0, -1, -2, -2, -2, -1, 0, 1, 2, 1

; The drum: by (half turn, glow)
IK_DrumMetas:
    dw IK_DrumMeta, IK_DrumMetaGlow, IK_DrumMetaTurned, IK_DrumMetaTurnedGlow

MACRO ik_drum_meta                      ; \1 = palette
    db 4
    db 0, 0, IK_T_DRUM + 0, \1
    db 0, 8, IK_T_DRUM + 1, \1
    db 8, 0, IK_T_DRUM + 2, \1
    db 8, 8, IK_T_DRUM + 3, \1
ENDM
MACRO ik_drum_meta_turned               ; half a turn: swapped, both flips
    db 4
    db 0, 0, IK_T_DRUM + 3, \1 | IK_XFLIP | IK_YFLIP
    db 0, 8, IK_T_DRUM + 2, \1 | IK_XFLIP | IK_YFLIP
    db 8, 0, IK_T_DRUM + 1, \1 | IK_XFLIP | IK_YFLIP
    db 8, 8, IK_T_DRUM + 0, \1 | IK_XFLIP | IK_YFLIP
ENDM
IK_DrumMeta:           ik_drum_meta IK_P_DRUM
IK_DrumMetaGlow:       ik_drum_meta IK_P_DRUM + 1
IK_DrumMetaTurned:     ik_drum_meta_turned IK_P_DRUM
IK_DrumMetaTurnedGlow: ik_drum_meta_turned IK_P_DRUM + 1

IK_DrumGlowPal:                         ; OBJ palette 4: the drum on the beat
    dw $0000, $10D4, $119D, $53DF

; --- Art (songs/scenes/ikazuchi/*.png, converted by tools/scenegfx.py) ------------
IK_BoxMap:    INCBIN "{SONG_GFX_DIR}/box.map"
IK_BoxAttr:   INCBIN "{SONG_GFX_DIR}/box.attr"
IK_BoxPal:    INCBIN "{SONG_GFX_DIR}/box.pal"
IK_SpritePal: INCBIN "{SONG_GFX_DIR}/sprites.pal"
    scene_align_tiles
IK_BoxTiles:    INCBIN "{SONG_GFX_DIR}/box.2bpp"
    scene_align_tiles
IK_SpriteTiles: INCBIN "{SONG_GFX_DIR}/sprites.2bpp"
