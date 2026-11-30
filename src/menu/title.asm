; Title screen (boot screen, STATE_TITLE). API: docs/engine-contract.md
; ("Menu API"). Runs from the front end's ROMX bank via farcall.
;
; Layout (20x18 tiles, static map from gfx/menu/make_menu_gfx.py):
;   rows 1-6   the game's name as a big logo (GAME_NAME in the generator)
;   rows 7-9   animation: the play screen's equalizer across the whole screen
;              (BG tiles, so it isn't held to 10 sprites per line), behind
;              the mascot, which hops on every beat (120 BPM) on the ground
;              line (row 10). There is no music here: EqSteps stands in for it
;   rows 12/14 PLAY / OPTIONS, cursor sprite + highlight band
;   row 16     hint band
; Up/Down choose, A confirms, Start always means PLAY.
; Sprites: 0 cursor, 1-4 mascot (16x16).

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "src/menu/front.inc"

DEF TITLE_BEAT    EQU 30        ; frames per beat (~120 BPM)
DEF MASCOT_X      EQU 72        ; screen x of the mascot's 16x16 block (centered)
DEF MASCOT_Y      EQU TITLE_TRACK_ROW * 8 - 16  ; block top: feet on the ground line

DEF EQ_BARS       EQU 20        ; one per column; heights are in 1/8 px
DEF EQ_DECAY      EQU 3         ; per frame (as in play)
DEF EQ_BEAT       EQU 24        ; every beat: every bar at least 3-7 px
DEF EQ_STEP       EQU TITLE_BEAT / 2    ; frames per step of EqSteps (an 8th)
DEF EQ_NONE       EQU $FF       ; EqSteps: nothing
DEF EQ_HUMP       EQU 9         ; columns a kick lifts
DEF EQ_RANDOM     EQU 31        ; random extra height, at most
    ASSERT EQ_STEP * 2 == TITLE_BEAT

DEF OAM_Y EQU 16
DEF OAM_X EQU 8

    front_section

; LCD off, interrupts off: draw the title, turn the LCD on.
TitleInit::
    call FrontBootInit          ; boot only: clears the front end's WRAM
    call FrontLoadGfx
    ld a, 1                     ; logo + mascot tiles over the rank letters
    ldh [rVBK], a
    ld hl, MenuTitleTiles
    ld de, $8000 + TT_FIRST * 16
    ld bc, MenuTitleTiles.end - MenuTitleTiles
    call FrontMemCopy
    xor a
    ldh [rVBK], a
    ld hl, TitleScreenTiles
    ld de, TitleScreenAttrs
    call FrontDrawScreen
    call EqInit
    ld a, [wTitleCursor]
    and 1
    ld [wTitleCursor], a
    ld a, TITLE_BEAT - 1        ; the first update starts beat 0
    ld [wTitleFrame], a
    ld a, $FF
    ld [wTitleBeat], a
    xor a
    ld [wTitleDirty], a
    call WriteHighlight         ; LCD off: VRAM is free
    call UpdateSprites
    ld a, FRONT_LCDC
    ldh [rLCDC], a
    ret

TitleUpdate::
    call FrontReadJoypad
    ld a, [wJoyPressed]
    bit PADB_START, a
    jr nz, .play                ; Start = PLAY
    bit PADB_A, a
    jr z, .noA
    ld a, [wTitleCursor]
    and a
    jr z, .play
    ld a, SE_CONFIRM
    call AudioPlaySE
    jp GoToOptions
.play
    ld a, SE_CONFIRM
    call AudioPlaySE
    jp GoToSongSelect
.noA
    and PAD_UP | PAD_DOWN
    jr z, .noMove
    ld a, [wTitleCursor]        ; two items: up and down both switch
    xor 1
    ld [wTitleCursor], a
    ld a, 1
    ld [wTitleDirty], a
    ASSERT SE_MOVE == 0
    xor a
    call AudioPlaySE
    call Rand                   ; a press lifts some bars, as in play
    and 15
    add 2                       ; columns 2-17
    call EqKick
.noMove
    ; animation clock: beat phase 0..TITLE_BEAT-1, beat count
    ld hl, wTitleFrame
    inc [hl]
    ld a, [hl]
    cp TITLE_BEAT
    jr c, .clock
    ld [hl], 0
    ld hl, wTitleBeat
    inc [hl]
.clock
    call EqUpdate
    ; fall through

UpdateSprites:
    ; cursor (sprite 0) next to the selected item
    ld a, [wTitleCursor]
    and a
    ld b, TITLE_PLAY_ROW * 8 + OAM_Y
    jr z, .cursor
    ld b, TITLE_OPTIONS_ROW * 8 + OAM_Y
.cursor
    ld c, (TITLE_ITEM_COL - 2) * 8 + OAM_X + 2
    call PutCursorSprite

    ; mascot (sprites 1-4): hops between beats, arms up as a note arrives,
    ; blinks every 4th beat
    ld a, [wTitleFrame]
    ld e, a
    ld d, 0
    ld hl, HopTable
    add hl, de
    ld a, MASCOT_Y + OAM_Y
    sub [hl]
    ld b, a                     ; b = OAM y of the top half
    ld a, [wTitleFrame]
    ld c, T_MASCOT_TOP + 2      ; arms up
    cp 6
    jr c, .pose
    ld c, T_MASCOT_TOP
    ld d, a
    ld a, [wTitleBeat]
    and 3
    jr nz, .pose
    ld a, d
    sub 12
    cp 5
    jr nc, .pose
    inc c                       ; blink
.pose
    ld hl, wShadowOAM + 4
    ld e, MASCOT_X + OAM_X
    ld d, OAMF_BANK1 | OPAL_MASCOT
    call .half
    ld e, MASCOT_X + OAM_X + 8
    ld d, OAMF_BANK1 | OAMF_XFLIP | OPAL_MASCOT
    call .half

    ret

; hl = OAM entry, b = y (top), c = top tile, e = x, d = attributes:
; a 8x16 half of the mascot (two sprites).
.half
    ld a, b
    ld [hli], a
    ld a, e
    ld [hli], a
    ld a, c
    ld [hli], a
    ld a, d
    ld [hli], a
    ld a, b
    add 8
    ld [hli], a
    ld a, e
    ld [hli], a
    ld a, T_MASCOT_BOTTOM
    ld [hli], a
    ld a, d
    ld [hli], a
    ret

; Hop height per beat phase (parabola, 12 px high).
HopTable:
    db 0, 2, 3, 4, 6, 7, 8, 9, 9, 10, 11, 11, 12, 12, 12
    db 12, 12, 12, 12, 11, 11, 10, 9, 9, 8, 7, 6, 4, 3, 2
    ASSERT @ - HopTable == TITLE_BEAT

; --- Equalizer --------------------------------------------------------------
; The front end's row buffer holds its rows: tiles written every frame, the
; attributes once.

; LCD off: palettes, attributes, all bars down.
EqInit:
    ld hl, MenuTitleEqPals
    ld b, TITLE_EQ_PAL_COUNT
.pal
    ld a, [hli]
    add a
    add a
    add a
    or BCPSF_AUTOINC
    ldh [rBCPS], a
    ld c, 8
.color
    ld a, [hli]
    ldh [rBCPD], a
    dec c
    jr nz, .color
    dec b
    jr nz, .pal

    ld a, TITLE_EQ_ROW
    ld b, TITLE_EQ_ROWS
    call FrontRowsInit
DEF EQ_ATTR_ROW = 0
    REPT TITLE_EQ_ROWS
    ld hl, MenuTitleEqAttrs
    ld de, wRowAttrs + EQ_ATTR_ROW * 32
    ld b, EQ_BARS
    call FrontMemCopySmall
DEF EQ_ATTR_ROW = EQ_ATTR_ROW + 1
    ENDR
    call FrontRowsFlush

    ld hl, wTitleEq
    ld b, EQ_BARS
    xor a
    ld [wTitleRand], a
    jp FrontMemFillSmall

; Once per frame, after the clock: decay, the beat, the step's kicks, then
; the bars' tiles into the row buffer.
EqUpdate:
    ld hl, wTitleEq
    ld b, EQ_BARS
.decay
    ld a, [hl]
    sub EQ_DECAY
    jr nc, .decayOk
    xor a
.decayOk
    ld [hli], a
    dec b
    jr nz, .decay

    ld a, [wTitleFrame]
    ld c, 0                     ; c = which half of the beat
    and a
    jr z, .beat
    cp EQ_STEP
    jr nz, EqDraw
    inc c
    jr .step
.beat
    ld de, wTitleEq             ; beat: every bar up a little
    ld b, EQ_BARS
.lift
    call Rand
    add EQ_BEAT
    ld l, a
    ld a, [de]
    cp l
    jr nc, .lifted
    ld a, l
    ld [de], a
.lifted
    inc e
    dec b
    jr nz, .lift
.step
    ld a, [wTitleBeat]
    and EQ_STEP_COUNT / 2 - 1
    add a
    add c                       ; a = step: 2 bytes each
    add a
    add LOW(EqSteps)
    ld l, a
    adc HIGH(EqSteps)
    sub l
    ld h, a
    ld a, [hli]
    push hl
    call EqKick
    pop hl
    ld a, [hl]
    call EqKick
    ; fall through

; wTitleEq -> the row buffer, for the next VBlank.
EqDraw:
    ld de, wTitleEq
    ld c, 0                     ; column
.bar
    ld a, [de]
    inc e
    push de
    swap a
    and $0F                     ; height in 2-px steps (0-12)
    ld b, a
    add a
    add b
    add LOW(EqCells)
    ld e, a
    adc HIGH(EqCells)
    sub e
    ld d, a
    ld h, HIGH(wRowTiles)
    ASSERT LOW(wRowTiles) == 0
    ld l, c
    ld a, [de]                  ; top
    inc de
    ld [hl], a
    set 5, l                    ; + 32
    ld a, [de]                  ; middle
    inc de
    ld [hl], a
    ld a, l
    add 32
    ld l, a
    ld a, [de]                  ; bottom
    ld [hl], a
    ASSERT TITLE_EQ_ROWS == 3
    pop de
    inc c
    ld a, c
    cp EQ_BARS
    jr nz, .bar
    jp FrontRowsReady

; a = column: lift the bars around it. EQ_NONE: nothing.
EqKick:
    cp EQ_NONE
    ret z
    sub EQ_HUMP / 2
    ld c, a                     ; may start left of the screen (wraps)
    ld de, EqHump
    ld b, EQ_HUMP
.bar
    ld a, c
    cp EQ_BARS
    jr nc, .next
    call Rand
    ld l, a
    ld a, [de]
    add l
    push af
    ld a, c
    add LOW(wTitleEq)
    ld l, a
    ld h, HIGH(wTitleEq)
    pop af
    cp [hl]
    jr c, .next
    ld [hl], a
.next
    inc de
    inc c
    dec b
    jr nz, .bar
    ret

; -> a = 0-31. Changes hl.
Rand:
    ld hl, wTitleRand
    ld a, [hl]
    add a
    add a
    add [hl]
    inc a                       ; x * 5 + 1
    ld [hl], a
    rrca
    rrca
    rrca
    and EQ_RANDOM
    ret

; Height of a kicked bar by its place in the hump, before the random part.
EqHump:
    db 40, 70, 100, 130, 150, 130, 100, 70, 40
    ASSERT @ - EqHump == EQ_HUMP
    ASSERT (150 + EQ_RANDOM) / 16 <= 12, "higher than EqCells"

; The steps, 8ths: the columns a kick is centered on, two each. A bass drum
; (left), a snare (right) and a tune wandering between them.
EqSteps:
    db 3, 10,         EQ_NONE, 12
    db 16, 8,         EQ_NONE, 11
    db 3, 13,         EQ_NONE, 10
    db 16, 7,         5, EQ_NONE
    db 3, 9,          EQ_NONE, 14
    db 16, 11,        EQ_NONE, 8
    db 3, 12,         3, 15
    db 16, 10,        17, 6
.end
DEF EQ_STEP_COUNT EQU (EqSteps.end - EqSteps) / 2
    ASSERT EQ_STEP_COUNT == 16

; Tiles of a bar (top, middle, bottom) by its height in 2-px steps.
EqCells:
    db T_BLANK, T_BLANK, T_BLANK
DEF EQ_H = 0
    REPT 4
    db T_BLANK, T_BLANK, T_EQ_2 + EQ_H
DEF EQ_H = EQ_H + 1
    ENDR
DEF EQ_H = 0
    REPT 4
    db T_BLANK, T_EQ_2 + EQ_H, T_EQ_FULL
DEF EQ_H = EQ_H + 1
    ENDR
DEF EQ_H = 0
    REPT 4
    db T_EQ_2 + EQ_H, T_EQ_FULL, T_EQ_FULL
DEF EQ_H = EQ_H + 1
    ENDR

; VBlank: the equalizer's rows, and the highlight band when the cursor moved.
TitleVBlank::
    call FrontRowsVBlank
    ld a, [wTitleDirty]
    and a
    ret z
    xor a
    ld [wTitleDirty], a
    ; fall through

; Highlight band (attributes) on the selected item, plain on the other.
WriteHighlight:
    ld a, 1
    ldh [rVBK], a
    ld a, [wTitleCursor]
    and a
    ld b, PAL_SEL
    ld c, PAL_TEXT
    jr z, .set
    ld b, PAL_TEXT
    ld c, PAL_SEL
.set
    ld hl, $9800 + TITLE_PLAY_ROW * 32 + TITLE_HILITE_COL
    ld a, b
    REPT TITLE_HILITE_W
        ld [hli], a
    ENDR
    ld hl, $9800 + TITLE_OPTIONS_ROW * 32 + TITLE_HILITE_COL
    ld a, c
    REPT TITLE_HILITE_W
        ld [hli], a
    ENDR
    xor a
    ldh [rVBK], a
    ret

SECTION "Title WRAM", WRAM0
wTitleFrame:: db                ; beat phase 0..TITLE_BEAT-1
wTitleBeat::  db                ; beats since the title appeared
wTitleDirty:  db                ; highlight band must move

SECTION "Title equalizer", WRAM0, ALIGN[5]
wTitleEq::    ds EQ_BARS        ; bar heights, 1/8 px (one 256-byte page)
wTitleRand:   db
