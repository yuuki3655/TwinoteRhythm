; Scene for SakuraRanbu (songs/sakura_ranbu.py, 164 BPM, 52 bars).
; songc INCLUDEs this file inside the song's section and puts
; SakuraRanbu_Scene and SakuraRanbu_SceneDef in the header.
; 1 beat = 21.85 frames.
;
; A custom scene (docs/custom-scenes.md): a crimson night with a full moon,
; a five-storied pagoda and a cherry tree in bloom (songs/scenes/sakura_ranbu/
; make_art.py draws the art). Cherry petals fall across the picture, swaying
; and tumbling; every hit blows a gust that pushes them sideways. The script
; sets how many petals fall, how fast and how windy it is, and the sky's
; color, section by section:
;   beats   0-16   intro        a dark red sky, a few petals
;   beats  16-32   hook         crimson, more petals
;   beats  32-64   verse        deep crimson
;   beats  64-80   pre-chorus   scarlet, petals falling faster
;   beats  80-112  chorus       a flash, then vermilion: a storm of petals
;   beats 112-128  guitar       a dark sky, the moon turns red, the petals
;                               blown sideways
;   beats 128-144  break        an indigo night, pale blossoms, few petals
;   beats 144-160  pre-chorus   scarlet again
;   beats 160-192  last chorus  a flash, then orange-vermilion, every petal
;   beats 192-204  outro        crimson
;   beat  204      end          the last petals fall, the sky darkens
;
; Scene tiles: 0-30 box, 34-37 moon, 38-39 petals.
; OAM slots: 0-3 moon, 4-15 petals.

INCLUDE "src/scene/scene.inc"
INCLUDE "{SONG_GFX_DIR}/gfx.inc"

; scene tiles
DEF SR_T_MOON  EQU 34
DEF SR_T_PETAL EQU 38                   ; + 0 large, + 1 small
ASSERT SCENEGFX_BOX_TILES <= SR_T_MOON, "the box has too many tiles"

; tiles of songs/scenes/sakura_ranbu/sprites.png
DEF SH_MOON  EQU 0                      ; 4 tiles: top left, top right, bottom left, bottom right
DEF SH_PETAL EQU 4                      ; 2 tiles

; OAM slots
DEF SR_S_MOON  EQU 0
DEF SR_S_PETAL EQU 4
DEF SR_MAX     EQU 12                   ; petals

DEF OAM_Y_OFS EQU 16                    ; OAM coordinates = screen + these
DEF OAM_X_OFS EQU 8

; screen positions (the box is at x 88, y 16)
DEF SR_BOX_X  EQU 88
DEF SR_BOX_Y  EQU 16
DEF SR_MOON_X EQU SR_BOX_X + 37
DEF SR_MOON_Y EQU SR_BOX_Y + 5

; Petals live in box pixels: y SR_TOP-SR_BOTTOM, x SR_LEFT-SR_RIGHT (with a
; sway of +-2 px they stay inside the box's frame). They are born at the top
; at x 8-71 (right of SR_RIGHT they are alive but not drawn, so the wind
; blows them in from the right edge).
DEF SR_TOP     EQU 2
DEF SR_BOTTOM  EQU 44
DEF SR_LEFT    EQU 4
DEF SR_RIGHT   EQU 58
DEF SR_SPAWN_X EQU 8
DEF SR_VY_MIN  EQU 48                   ; fall speed: 1/256 px a frame
DEF SR_SPAWN_CHANCE EQU 16              ; a waiting petal is born with 16/256 a frame
DEF SR_GUST_FRAMES EQU 10               ; a hit's gust
DEF SR_GUST_WIND   EQU 160              ; added to the wind during a gust
DEF SR_MAX_STEPS   EQU 4                ; frames of motion per update at most

; wSceneUser
RSSET 0
DEF SR_COUNT  RB 1                      ; petals the script wants (0-12)
DEF SR_FALL   RB 1                      ; added to every petal's fall speed
DEF SR_WIND   RB 1                      ; leftward drift, 1/256 px a frame
DEF SR_GUST   RB 1                      ; frames left of a gust
DEF SR_COMBO  RB 1                      ; wCombo seen last
DEF SR_STEPS  RB 1                      ; frames of motion left in this update
DEF SR_INDEX  RB 1                      ; petal being moved
DEF SR_TICK   RB 1                      ; (song frame / 8) mod 32, for drawing
DEF SR_PETALS RB 0                      ; SR_MAX petals:
; one petal (VY 0 = waiting to be born)
DEF P_VY    EQU 0                       ; fall speed, 1/256 px a frame
DEF P_YSUB  EQU 1
DEF P_Y     EQU 2
DEF P_XSUB  EQU 3
DEF P_X     EQU 4
DEF P_PHASE EQU 5                       ; bit 0 tile, bit 1 palette, all: sway/tumble phase
DEF SR_SIZE EQU 6
RSSET _RS + SR_MAX * SR_SIZE
ASSERT _RS <= SCENE_USER_SIZE

; sky colors (box color 2)
DEF RGB_SR_INTRO   EQU $144B            ; dark red
DEF RGB_SR_CRIMSON EQU $1C77            ; the box's own
DEF RGB_SR_VERSE   EQU $1853
DEF RGB_SR_SCARLET EQU $18BA
DEF RGB_SR_CHORUS  EQU $14FD            ; vermilion
DEF RGB_SR_FLASH   EQU $735F
DEF RGB_SR_STORM   EQU $1028
DEF RGB_SR_BREAK   EQU $3486            ; indigo
DEF RGB_SR_LAST    EQU $159E            ; orange-vermilion
DEF RGB_SR_PALE    EQU $773D            ; pale blossoms (box color 3) in the break
DEF RGB_SR_MOON_1  EQU $0C4F            ; the red moon (OBJ palette 0)
DEF RGB_SR_MOON_2  EQU $14B9
DEF RGB_SR_MOON_3  EQU $29BF

SakuraRanbu_SceneDef:
    scene_def_show   0                  ; no default components
    scene_def_tiles  SR_BoxTiles, 0, SCENEGFX_BOX_TILES
    scene_def_tiles  SR_SpriteTiles + SH_MOON * 16, SR_T_MOON, 4
    scene_def_tiles  SR_SpriteTiles + SH_PETAL * 16, SR_T_PETAL, 2
    scene_def_box    SR_BoxMap, SR_BoxAttr
    scene_def_bgpal  SR_BoxPal
    scene_def_objpal SR_SpritePal, 0, SCENEGFX_SPRITES_PALS
    scene_def_update SR_Update
    scene_def_end

; --- Script ----------------------------------------------------------------------

; How many petals fall (\1, 0-12), how fast (\2: added to the fall speed)
; and how windy it is (\3).
MACRO sr_petals
    ASSERT (\1) <= SR_MAX
    scene_set SR_COUNT, \1
    scene_set SR_FALL, \2
    scene_set SR_WIND, \3
ENDM

; Wait until half a beat after beat \1.
MACRO sr_wait_half
    scene_wait_frame ((2 * (\1) + 1) * SCENE_FPM_X100 + SONG_BPM * 100) / (SONG_BPM * 200)
ENDM

; A flash on a chorus's first downbeat, then sky \2 half a beat later.
MACRO sr_flash
    scene_call SR_Flash
    sr_wait_half \1
    scene_call \2
ENDM

SakuraRanbu_Scene:
    scene_default                       ; the definition's colors
    scene_call SR_SkyIntro
    sr_petals 3, 0, 40
    scene_wait_beat 16                  ; hook
    scene_call SR_SkyCrimson
    sr_petals 6, 0, 64
    scene_wait_beat 32                  ; verse
    scene_call SR_SkyVerse
    sr_petals 5, 0, 48
    scene_wait_beat 64                  ; pre-chorus
    scene_call SR_SkyScarlet
    sr_petals 8, 32, 80
    scene_wait_beat 80                  ; chorus
    sr_petals 12, 64, 112
    sr_flash 80, SR_SkyChorus
    scene_wait_beat 96
    sr_flash 96, SR_SkyChorus
    scene_wait_beat 112                 ; guitar: the red moon
    scene_call SR_SkyStorm
    scene_call SR_MoonRed
    sr_petals 10, 96, 192
    scene_wait_beat 128                 ; break
    scene_default                       ; the pale moon again
    scene_call SR_SkyBreak
    sr_petals 4, 0, 24
    scene_wait_beat 144                 ; pre-chorus
    scene_default                       ; the blossoms' own color
    scene_call SR_SkyScarlet
    sr_petals 8, 32, 80
    scene_wait_beat 160                 ; last chorus
    sr_petals 12, 96, 128
    sr_flash 160, SR_SkyLast
    scene_wait_beat 176
    sr_flash 176, SR_SkyLast
    scene_wait_beat 192                 ; outro
    scene_call SR_SkyCrimson
    sr_petals 6, 32, 64
    scene_wait_beat 204                 ; the end: the last petals fall
    scene_call SR_SkyIntro
    sr_petals 0, 0, 40
    scene_end

; Sky colors (box color 2).
MACRO sr_sky
\1:
    ld a, SCENE_COL_SKY
    ld de, \2
    jp SceneSetBGColor
ENDM
    sr_sky SR_SkyIntro, RGB_SR_INTRO
    sr_sky SR_SkyCrimson, RGB_SR_CRIMSON
    sr_sky SR_SkyVerse, RGB_SR_VERSE
    sr_sky SR_SkyScarlet, RGB_SR_SCARLET
    sr_sky SR_SkyChorus, RGB_SR_CHORUS
    sr_sky SR_Flash, RGB_SR_FLASH
    sr_sky SR_SkyStorm, RGB_SR_STORM
    sr_sky SR_SkyLast, RGB_SR_LAST

SR_SkyBreak:
    ld a, SCENE_COL_SKY
    ld de, RGB_SR_BREAK
    call SceneSetBGColor
    ld a, SCENE_COL_LIGHT               ; the blossoms, pale in the night
    ld de, RGB_SR_PALE
    jp SceneSetBGColor

SR_MoonRed:
    ld a, 0 * 4 + 1
    ld de, RGB_SR_MOON_1
    call SceneSetOBJColor
    ld a, 0 * 4 + 2
    ld de, RGB_SR_MOON_2
    call SceneSetOBJColor
    ld a, 0 * 4 + 3
    ld de, RGB_SR_MOON_3
    jp SceneSetOBJColor

; --- Update hook -----------------------------------------------------------------

; Every update: when the clock runs, a gust on a hit and the petals' motion
; (one step per song frame since the last update); then the sprites.
SR_Update:
    ld a, [wSceneFrame + 1]             ; $FFFF: the clock has not started
    inc a
    jr z, .draw

    ld a, [wCombo]                      ; a hit: a gust
    ld hl, wSceneUser + SR_COMBO
    cp [hl]
    ld [hl], a
    jr z, .noHit
    and a
    jr z, .noHit
    ld a, SR_GUST_FRAMES
    ld [wSceneUser + SR_GUST], a
.noHit
    ld a, [wSceneDelta]                 ; 0 while paused
    and a
    jr z, .draw
    cp SR_MAX_STEPS
    jr c, .steps
    ld a, SR_MAX_STEPS
.steps
    ld [wSceneUser + SR_STEPS], a
.step
    call SR_Step
    ld hl, wSceneUser + SR_GUST
    ld a, [hl]
    and a
    jr z, .calm
    dec [hl]
.calm
    ld hl, wSceneUser + SR_STEPS
    dec [hl]
    jr nz, .step

.draw
    ld b, SR_MOON_Y
    ld c, SR_MOON_X
    ld hl, SR_MoonMeta
    ld a, SR_S_MOON
    call SceneDrawMetasprite
    jp SR_DrawPetals

; One frame of motion for every petal: fall, drift left with the wind; a
; petal that leaves the picture is born again at the top (or waits, when
; the script wants fewer petals now). A waiting petal is born at random.
SR_Step:
    ld a, [wSceneUser + SR_GUST]
    and a
    ld a, [wSceneUser + SR_WIND]
    jr z, .wind
    add SR_GUST_WIND
    jr nc, .wind
    ld a, $FF
.wind
    ld c, a                             ; c = wind
    ld a, [wSceneUser + SR_FALL]
    ld b, a                             ; b = extra fall speed
    xor a
    ld [wSceneUser + SR_INDEX], a
    ld hl, wSceneUser + SR_PETALS
.petal
    ld d, h                             ; de = the petal
    ld e, l
    ld a, [hli]                         ; P_VY
    and a
    jr z, .waiting
    add b
    jr nc, .fall
    ld a, $FF
.fall
    add [hl]                            ; P_YSUB
    ld [hli], a
    ld a, [hl]                          ; P_Y
    adc 0
    ld [hli], a
    cp SR_BOTTOM
    jr nc, .gone
    ld a, [hl]                          ; P_XSUB
    sub c
    ld [hli], a
    ld a, [hl]                          ; P_X
    sbc 0
    ld [hl], a
    cp SR_LEFT
    jr c, .gone
.next
    ld hl, SR_SIZE
    add hl, de
    ld a, [wSceneUser + SR_INDEX]
    inc a
    ld [wSceneUser + SR_INDEX], a
    cp SR_MAX
    jr nz, .petal
    ret

.gone                                   ; born again, or wait
    call .wanted
    jr c, .born
    xor a
    ld [de], a                          ; P_VY = 0: waiting
    jr .next
.waiting
    call .wanted
    jr nc, .next
    push bc
    call SceneRand
    pop bc
    cp SR_SPAWN_CHANCE
    jr nc, .next
.born
    call SR_Born
    jr .next

; carry = this petal is one of the SR_COUNT the script wants
.wanted
    ld a, [wSceneUser + SR_COUNT]
    ld h, a
    ld a, [wSceneUser + SR_INDEX]
    cp h
    ret

; de = petal: born at the top, at a random x, speed and phase. Keeps bc, de.
SR_Born:
    push bc
    call SceneRand
    rrca
    rrca
    rrca
    and 31
    add SR_VY_MIN
    ld h, d
    ld l, e
    ld [hli], a                         ; P_VY
    xor a
    ld [hli], a                         ; P_YSUB
    ld a, SR_TOP
    ld [hli], a                         ; P_Y
    xor a
    ld [hli], a                         ; P_XSUB
    push hl
    call SceneRand
    pop hl
    rrca
    rrca
    and 63
    add SR_SPAWN_X
    ld [hli], a                         ; P_X
    push hl
    call SceneRand
    pop hl
    ld [hl], a                          ; P_PHASE
    pop bc
    ret

; The petals' sprites: swaying (+-2 px), tumbling (flips), two sizes and
; two pinks; waiting petals and petals right of SR_RIGHT are hidden.
SR_DrawPetals:
    ld a, [wSceneFrame]
    rrca
    rrca
    rrca
    and 31
    ld [wSceneUser + SR_TICK], a
    ld hl, wSceneUser + SR_PETALS
    ld de, wShadowOAM + SR_S_PETAL * 4
.petal
    push hl
    ld a, [hli]                         ; P_VY
    and a
    jr z, .hide
    inc hl
    ld a, [hli]                         ; P_Y
    add SR_BOX_Y + OAM_Y_OFS
    ld b, a                             ; b = OAM y
    inc hl
    ld a, [hli]                         ; P_X
    cp SR_RIGHT
    jr nc, .hide
    ld c, a                             ; c = x
    ld a, b
    ld [de], a                          ; OAM y
    ld b, [hl]                          ; b = P_PHASE
    ld a, [wSceneUser + SR_TICK]
    add b
    and 15
    add LOW(SR_Sway)
    ld l, a
    adc HIGH(SR_Sway)
    sub l
    ld h, a
    ld a, [hl]
    add c
    add SR_BOX_X + OAM_X_OFS
    inc e
    ld [de], a                          ; OAM x
    ld a, b
    and 1
    add SCENE_FIRST_TILE + SR_T_PETAL
    inc e
    ld [de], a                          ; tile
    ld a, [wSceneUser + SR_TICK]        ; tumble: a new flip every 16 frames
    srl a
    add b
    and 3
    swap a
    add a                               ; bits 5-6: X and Y flip
    bit 1, b
    jr z, .pink
    or 2                                ; OBJ palette 2: deeper pink
    jr .attr
.pink
    or 1                                ; OBJ palette 1
.attr
    or SCENE_ATTR_BANK1
    inc e
    ld [de], a
    dec e
    dec e
    dec e
    jr .next
.hide
    xor a
    ld [de], a                          ; OAM y 0: hidden
.next
    pop hl
    ld bc, SR_SIZE
    add hl, bc
    ld a, e
    add 4
    ld e, a
    cp LOW(wShadowOAM + (SR_S_PETAL + SR_MAX) * 4)
    jr nz, .petal
    ret

SR_Sway:                                ; px, one step every 8 frames
    db 0, 1, 1, 2, 2, 2, 1, 1, 0, -1, -1, -2, -2, -2, -1, -1

SR_MoonMeta:
    db 4
    db 0, 0, SR_T_MOON + 0, 0
    db 0, 8, SR_T_MOON + 1, 0
    db 8, 0, SR_T_MOON + 2, 0
    db 8, 8, SR_T_MOON + 3, 0

; --- Art (songs/scenes/sakura_ranbu/*.png, converted by tools/scenegfx.py) --------
SR_BoxMap:    INCBIN "{SONG_GFX_DIR}/box.map"
SR_BoxAttr:   INCBIN "{SONG_GFX_DIR}/box.attr"
SR_BoxPal:    INCBIN "{SONG_GFX_DIR}/box.pal"
SR_SpritePal: INCBIN "{SONG_GFX_DIR}/sprites.pal"
    scene_align_tiles
SR_BoxTiles:    INCBIN "{SONG_GFX_DIR}/box.2bpp"
    scene_align_tiles
SR_SpriteTiles: INCBIN "{SONG_GFX_DIR}/sprites.2bpp"
