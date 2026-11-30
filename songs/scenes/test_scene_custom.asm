; Scene for songs/test_scene_custom.asm (tests/test_scene_custom.py): a custom
; scene that uses every part of the scene definition, the helpers and the new
; script commands. Art: songs/scenes/test_scene_custom/*.png (tools/scenegfx.py).
;
; Scene tiles: 0-7 box, 8-13 sprite sheet (8-11 a 2x2 figure, 12-13 two
; animation tiles), 14-15 the animation streamed by the hook, 16-27 burst
; target. 28-36 stay the built-in equalizer and emote tiles; 39 gets a
; marker byte from the init hook.
;   frame   0   scene_default (base: equalizer only), scene_call, scene_set
;   frame  60   scene_show: the default mascot joins (slots 0-5)
;   frame 120   scene_show: the mascot leaves; scene_tiles (2 tiles)
;   frame 200   burst: 9 tile jobs (the 9th finds the queue full), 17 cells
;               (the 17th finds the queue full)
;   frame 400   scene_default again
; The update hook draws the figure in slots 22-25 every update, counts
; updates and frames, and on every beat queues an animation tile (sheet
; tile 4 or 5 into scene tile 14) and a cell (column beat & 7, row 6).

INCLUDE "src/scene/scene.inc"
INCLUDE "{SONG_GFX_DIR}/gfx.inc"

RSSET 0
DEF TSC_INIT     RB 1                   ; $C5 from the init hook
DEF TSC_UPDATES  RB 2                   ; update hook calls
DEF TSC_FRAMES   RB 2                   ; sum of wSceneDelta
DEF TSC_SET      RB 1                   ; scene_set writes $42
DEF TSC_CALLS    RB 1                   ; scene_call count
DEF TSC_BEAT     RB 1                   ; beat count the hook saw last
DEF TSC_FULL     RB 1                   ; SceneQueueTiles calls that found the queue full
DEF TSC_NEXT     RB 1                   ; next free slot after the figure
DEF TSC_CELLFULL RB 1                   ; SceneQueueCell calls that found the queue full
DEF TSC_HOOKBEATS RB 1                  ; beats the hook handled

DEF TSC_BOX    EQU 0
DEF TSC_SPR    EQU TSC_BOX + SCENEGFX_BOX_TILES
DEF TSC_ANIM   EQU 14                   ; streamed by the hook
DEF TSC_BURST  EQU 16
DEF TSC_BURST_TILES EQU 12
DEF TSC_SLOT   EQU 22                   ; the stars' slots: the stars are off
ASSERT TSC_SPR + SCENEGFX_SPRITES_TILES <= TSC_ANIM
ASSERT TSC_BURST + TSC_BURST_TILES <= T_EQ_2 - SCENE_FIRST_TILE, "keep the equalizer's tiles"
ASSERT SCENEGFX_SPRITES_PALS <= 3, "OBJ palettes 3-5 are the equalizer's"

DEF RGB_TSC_SKY2 EQU $7C1F              ; set by the hook on beat 4

TestSceneCustom_SceneDef::
    scene_def_show   SCENE_SHOW_EQ
    scene_def_tiles  TSC_BoxTiles, TSC_BOX, SCENEGFX_BOX_TILES
    scene_def_tiles  TSC_SpriteTiles, TSC_SPR, SCENEGFX_SPRITES_TILES
    scene_def_box    TSC_BoxMap, TSC_BoxAttr
    scene_def_bgpal  TSC_BoxPal
    scene_def_objpal TSC_SpritePal, 0, SCENEGFX_SPRITES_PALS
    scene_def_init   TSC_Init
    scene_def_update TSC_Update
    scene_def_end

TestSceneCustom_Scene::
    scene_default
    scene_call TSC_Called
    scene_call TSC_Called
    scene_set TSC_SET, $42
    scene_wait_frame 60
    scene_show SCENE_SHOW_EQ | SCENE_SHOW_MASCOT
    scene_wait_frame 120
    scene_show SCENE_SHOW_EQ
    scene_tiles TSC_SpriteTiles + 4 * 16, TSC_ANIM, 2
    scene_wait_frame 200
    scene_call TSC_Burst
    scene_wait_frame 400
    scene_default
    scene_end

TSC_Called:
    ld hl, wSceneUser + TSC_CALLS
    inc [hl]
    ret

; LCD off: wSceneUser is zeroed already; VRAM may be written directly.
TSC_Init:
    ld a, $C5
    ld [wSceneUser + TSC_INIT], a
    ld a, 1
    ldh [rVBK], a
    ld a, $A5                           ; marker: first byte of scene tile 39
    ld [$8000 + (SCENE_FIRST_TILE + 39) * 16], a
    xor a
    ldh [rVBK], a
    ret

TSC_Update:
    ld hl, wSceneUser + TSC_UPDATES
    inc [hl]
    jr nz, .counted
    inc hl
    inc [hl]
.counted
    ld a, [wSceneDelta]
    ld hl, wSceneUser + TSC_FRAMES
    add [hl]
    ld [hli], a
    ld a, 0
    adc [hl]
    ld [hl], a

    ld hl, TSC_Figure                   ; the figure: x follows the beat
    ld a, [wScenePhase + 2]
    swap a
    and $0F
    add 120
    ld c, a
    ld b, 40
    ld a, TSC_SLOT
    call SceneDrawMetasprite
    ld [wSceneUser + TSC_NEXT], a

    ld a, [wSceneFrame + 1]             ; only after the clock starts
    inc a
    ret z
    ld a, [wScenePhase + 3]
    ld hl, wSceneUser + TSC_BEAT
    cp [hl]
    ret z
    ld [hl], a
    ld hl, wSceneUser + TSC_HOOKBEATS
    inc [hl]
    cp 4                                ; beat 4: an OBJ and a BG color
    jr nz, .notFour
    ld a, 1 * 4 + 1
    ld de, $03E0
    call SceneSetOBJColor
    ld a, SCENE_COL_SKY
    ld de, RGB_TSC_SKY2
    call SceneSetBGColor
.notFour
    ld a, [wScenePhase + 3]             ; animation: sheet tile 4 + (beat & 1)
    and 1
    swap a                              ; * 16 bytes
    add LOW(TSC_SpriteTiles + 4 * 16)
    ld l, a
    adc HIGH(TSC_SpriteTiles + 4 * 16)
    sub l
    ld h, a
    ld a, TSC_ANIM
    ld b, 1
    call SceneQueueTiles
    ld a, [wScenePhase + 3]             ; a cell on the box's bottom row
    and 7
    ld b, a
    ld c, 6
    ld d, TSC_SPR + 4
    ld e, $20                           ; X flip
    call SceneQueueCell
    ret

; Frame 200: TSC_BurstJobs fills the tile queue (8 jobs, 16 tiles: two
; VBlanks, job 2 split across them) and its 9th job finds the queue full;
; 17 cells fill the cell queue (16) and the 17th is refused.
TSC_Burst:
    ld de, TSC_BurstJobs
    ld c, 9
.job
    push bc
    ld a, [de]                          ; hl = TSC_BurstTiles + source * 16
    inc de
    swap a
    add LOW(TSC_BurstTiles)
    ld l, a
    adc HIGH(TSC_BurstTiles)
    sub l
    ld h, a
    ld a, [de]
    inc de
    ld b, a                             ; (first)
    ld a, [de]
    inc de
    push de
    ld c, b
    ld b, a
    ld a, c
    call SceneQueueTiles
    jr nc, .queued
    ld hl, wSceneUser + TSC_FULL
    inc [hl]
.queued
    pop de
    pop bc
    dec c
    jr nz, .job

    ld c, 0                             ; 17 cells: row 0 columns 0-8, row 1 0-7
.cell
    push bc
    ld a, c
    ld b, a
    ld c, 0
    cp 9
    jr c, .row
    sub 9
    ld b, a
    inc c
.row
    ld d, TSC_BURST
    ld e, 0
    call SceneQueueCell
    jr nc, .cellQueued
    ld hl, wSceneUser + TSC_CELLFULL
    inc [hl]
.cellQueued
    pop bc
    inc c
    ld a, c
    cp 17
    jr nz, .cell
    ret

; source burst tile, first scene tile, count
TSC_BurstJobs:
    db 0, TSC_BURST + 0, 3
    db 3, TSC_BURST + 3, 3
    db 6, TSC_BURST + 6, 3              ; split: 2 tiles in the first VBlank
    db 9, TSC_BURST + 9, 3
    db 12, TSC_BURST + 0, 1             ; second VBlank: tiles 16-19 again
    db 13, TSC_BURST + 1, 1
    db 14, TSC_BURST + 2, 1
    db 15, TSC_BURST + 3, 1
    db 0, TSC_BURST + 4, 1              ; the queue is full: not queued

TSC_Figure:                             ; 2x2, OBJ palette 0
    db 4
    db 0, 0, TSC_SPR + 0, 0
    db 0, 8, TSC_SPR + 1, 0
    db 8, 0, TSC_SPR + 2, 0
    db 8, 8, TSC_SPR + 3, 0

TSC_BoxMap:    INCBIN "{SONG_GFX_DIR}/box.map"
TSC_BoxAttr:   INCBIN "{SONG_GFX_DIR}/box.attr"
TSC_BoxPal:    INCBIN "{SONG_GFX_DIR}/box.pal"
TSC_SpritePal: INCBIN "{SONG_GFX_DIR}/sprites.pal"
    scene_align_tiles
TSC_BoxTiles:    INCBIN "{SONG_GFX_DIR}/box.2bpp"
    scene_align_tiles
TSC_SpriteTiles: INCBIN "{SONG_GFX_DIR}/sprites.2bpp"
    scene_align_tiles
TSC_BurstTiles::                        ; burst tile n: every byte n + 1
    FOR N, 16
        ds 16, N + 1
    ENDR
