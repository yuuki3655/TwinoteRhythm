; Front end: helpers shared by the title, song select, results and options
; screens. Everything here runs from the front end's ROMX bank (see
; front.inc); it never maps another bank (the ROM0 helpers SongReadHeader,
; PreviewSong, SaveReadRecord, ... do that and map this bank back).

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "src/menu/front.inc"

    front_section

; Boot only (called by TitleInit while hFrameCounter is still 0): clear the
; front end's persistent WRAM (test hooks, counters, remembered cursors),
; since WRAM starts out random.
FrontBootInit::
    ldh a, [hFrameCounter]
    ld b, a
    ldh a, [hFrameCounter + 1]
    or b
    ret nz
    ; no screen change can be pending while the boot screen is being set up
    ld [wPending], a
    ld [wDebugGoTo], a
    ld hl, wFrontKeep
    ld bc, wFrontKeepEnd - wFrontKeep
    xor a
    jp FrontMemFill

; LCD off: palettes, scroll registers and the common tiles (font, icons,
; logos, rank letters).
FrontLoadGfx::
    xor a
    ldh [rSCX], a
    ldh [rSCY], a
    ldh [rSTAT], a
    ld a, BCPSF_AUTOINC
    ldh [rBCPS], a
    ld hl, MenuBGPalettes
    ld b, 8 * 8
.bgPal
    ld a, [hli]
    ldh [rBCPD], a
    dec b
    jr nz, .bgPal
    ld a, BCPSF_AUTOINC
    ldh [rOCPS], a
    ld hl, MenuOBJPalettes
    ld b, OBJ_PAL_COUNT * 8
.objPal
    ld a, [hli]
    ldh [rOCPD], a
    dec b
    jr nz, .objPal

    xor a
    ldh [rVBK], a
    ld hl, MenuMiscTiles
    ld de, $8000
    ld bc, MenuMiscTiles.end - MenuMiscTiles
    call FrontMemCopy
    ld hl, MenuFont0
    ld de, $8000 + $20 * 16
    ld bc, MenuFont0.end - MenuFont0
    call FrontMemCopy
    ld hl, MenuTiles0
    ld de, $8000 + TS0_FIRST * 16
    ld bc, MenuTiles0.end - MenuTiles0
    call FrontMemCopy
    ld a, 1
    ldh [rVBK], a
    ; bank 1 tiles 0-$1F too: the play screen draws its lanes there, and
    ; cells that point at bank 1 tile 0 must show the blank tile again
    ld hl, MenuMiscTiles
    ld de, $8000
    ld bc, MenuMiscTiles.end - MenuMiscTiles
    call FrontMemCopy
    ld hl, MenuFont1
    ld de, $8000 + $20 * 16
    ld bc, MenuFont1.end - MenuFont1
    call FrontMemCopy
    ld hl, MenuTiles1
    ld de, $8000 + TS1_FIRST * 16
    ld bc, MenuTiles1.end - MenuTiles1
    call FrontMemCopy
    xor a
    ldh [rVBK], a
    ld [wRowsDirty], a
    ld [wRowsBlocks], a         ; no row buffer until FrontRowsInit
    ld a, $FF                   ; ignore buttons held from the last screen
    ld [wJoyPrev], a
    xor a
    ld [wRepeatTimer], a
    ret

; LCD off: copy a 20x18 screen (hl = tiles, de = attributes) to map $9800.
FrontDrawScreen::
    push de
    ld de, $9800
    call .copy
    pop hl
    ld a, 1
    ldh [rVBK], a
    ld de, $9800
    call .copy
    xor a
    ldh [rVBK], a
    ret
.copy
    ld c, 18
.row
    ld b, 20
    call FrontMemCopySmall
    ld a, e
    add 12
    ld e, a
    adc d
    sub e
    ld d, a
    dec c
    jr nz, .row
    ret

; --- Row buffer ------------------------------------------------------------
; a = first screen row, b = number of rows (<= ROWBUF_ROWS): the rows the
; buffer stands for. Fills the buffer with blank tiles, attributes PAL_TEXT.
FrontRowsInit::
    ld [wRowsFirst], a
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, $9800
    add hl, de
    ld a, l
    ld [wRowsVram], a
    ld a, h
    ld [wRowsVram + 1], a
    ld a, b
    add a                       ; 32 bytes per row = 2 GDMA blocks
    ld [wRowsBlocks], a
    xor a
    ld [wRowsDirty], a
    ld hl, wRowTiles
    ld bc, ROWBUF_BYTES
    ld a, T_BLANK
    call FrontMemFill
    ld hl, wRowAttrs
    ld bc, ROWBUF_BYTES
    ld a, PAL_TEXT
    jp FrontMemFill

; a = screen row, c = column -> hl = its cell in wRowTiles (the attribute is
; at hl + ROWBUF_BYTES). Keeps bc, de.
FrontRowCell::
    ld hl, wRowsFirst
    sub [hl]
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, l
    add c
    ld l, a
    ld a, h
    adc HIGH(wRowTiles)
    ld h, a
    ASSERT LOW(wRowTiles) == 0
    ret

; a = screen row, b = attribute: set all 20 visible cells of that row.
FrontRowAttr::
    ld c, 0
    call FrontRowCell
    ld de, ROWBUF_BYTES
    add hl, de
    ld a, b
    ld b, 20
    jp FrontMemFillSmall

; a = screen row, b = tile, c = attribute: clear the row's 20 visible cells.
FrontRowClear::
    push bc
    ld c, 0
    call FrontRowCell
    pop bc
    push hl
    ld a, b
    ld b, 20
    call FrontMemFillSmall
    pop hl
    ld de, ROWBUF_BYTES
    add hl, de
    ld a, c
    ld b, 20
    jp FrontMemFillSmall

; LCD off: copy the row buffer to VRAM now.
FrontRowsFlush::
    ld a, [wRowsBlocks]
    and a
    ret z
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld b, h
    ld c, l                     ; bc = blocks * 16
    push bc
    ld hl, wRowsVram
    ld a, [hli]
    ld e, a
    ld d, [hl]
    push de
    ld hl, wRowTiles
    call FrontMemCopy
    pop de
    pop bc
    ld a, 1
    ldh [rVBK], a
    ld hl, wRowAttrs
    call FrontMemCopy
    xor a
    ldh [rVBK], a
    ld [wRowsDirty], a
    ret

; Mark the row buffer ready for the next VBlank.
FrontRowsReady::
    ld a, 1
    ld [wRowsDirty], a
    ret

; VBlank: copy the row buffer (tiles + attributes) with general-purpose DMA
; if it is ready. ~8 us per 16 bytes.
FrontRowsVBlank::
    ld a, [wRowsDirty]
    and a
    ret z
    xor a
    ld [wRowsDirty], a
    ldh [rVBK], a
    ld a, HIGH(wRowTiles)
    ldh [rHDMA1], a
    ld a, LOW(wRowTiles)
    ldh [rHDMA2], a
    ld hl, wRowsVram
    ld a, [hli]
    ld c, a
    ld b, [hl]
    ld a, b
    ldh [rHDMA3], a
    ld a, c
    ldh [rHDMA4], a
    ld a, [wRowsBlocks]
    dec a                       ; bit 7 = 0: general-purpose DMA, runs now
    ldh [rHDMA5], a
    ld a, 1
    ldh [rVBK], a
    ld a, HIGH(wRowAttrs)
    ldh [rHDMA1], a
    ld a, LOW(wRowAttrs)
    ldh [rHDMA2], a
    ld a, b
    ldh [rHDMA3], a
    ld a, c
    ldh [rHDMA4], a
    ld a, [wRowsBlocks]
    dec a
    ldh [rHDMA5], a
    xor a
    ldh [rVBK], a
    ret

; --- Save records ------------------------------------------------------------
; a = SongList index, c = difficulty -> wSaveRecord = that chart's best
; result. Test hook:
; while wFrontDebugRecord is nonzero, wFrontDebugRecordData is used instead
; of the save module.
FrontReadRecord::
    ld b, a
    ld a, [wFrontDebugRecord]
    and a
    ld a, b
    jp z, SaveReadRecord
    ld hl, wFrontDebugRecordData
    ld de, wSaveRecord
    ld b, SAVE_RECORD_SIZE
    jp FrontMemCopySmall

; wSaveRecord -> carry clear if it is a played song. Rank $FF means never
; played; a record with 0 plays counts as never played too.
FrontRecordPlayed::
    ld a, [wSaveRecord + SAVEREC_RANK]
    cp RANK_COUNT
    ccf
    ret c
    ld a, [wSaveRecord + SAVEREC_PLAYS]
    ld b, a
    ld a, [wSaveRecord + SAVEREC_PLAYS + 1]
    or b
    ret nz                      ; nc: played
    scf
    ret

; --- Input ---------------------------------------------------------------------
; Read the joypad -> wJoyHeld, wJoyPressed (new presses, PAD_* layout).
FrontReadJoypad::
    ld a, P1F_GET_DPAD
    ldh [rP1], a
    ldh a, [rP1]
    ldh a, [rP1]
    cpl
    and $0F
    swap a
    ld b, a
    ld a, P1F_GET_BTN
    ldh [rP1], a
    ldh a, [rP1]
    ldh a, [rP1]
    ldh a, [rP1]
    ldh a, [rP1]
    cpl
    and $0F
    or b
    ld b, a
    ld a, P1F_GET_NONE
    ldh [rP1], a
    ld a, [wJoyPrev]
    cpl
    and b
    ld [wJoyPressed], a
    ld a, b
    ld [wJoyHeld], a
    ld [wJoyPrev], a
    ret

; b = two directions (PAD_UP | PAD_DOWN or PAD_LEFT | PAD_RIGHT), c = the
; "minus" one of them -> a = -1, +1 or 0: a new press, or auto-repeat while
; held.
FrontRepeat::
    ld a, [wJoyPressed]
    and b
    jr z, .held
    ld b, a
    ld a, REPEAT_DELAY
    ld [wRepeatTimer], a
    ld a, b
    jr .dir
.held
    ld a, [wJoyHeld]
    and b
    ret z
    ld b, a
    ld hl, wRepeatTimer
    dec [hl]
    ld a, 0
    ret nz
    ld [hl], REPEAT_RATE
    ld a, b
.dir
    and c
    ld a, -1
    ret nz
    ld a, 1
    ret

; --- Text and numbers -----------------------------------------------------------
; Title (hl, b chars, 0-padded) -> tiles at de; unknown characters are blank.
FrontPutTitle::
.loop
    ld a, [hli]
    cp 'a'
    jr c, .upper
    cp 'z' + 1
    jr nc, .upper
    sub 'a' - 'A'
.upper
    cp $20
    jr c, .blank
    cp $60
    jr c, .store
.blank
    ld a, ' '
.store
    ld [de], a
    inc de
    dec b
    jr nz, .loop
    ret

; 0-terminated string hl -> de (raw tile numbers). de ends after it.
FrontPutString::
    ld a, [hli]
    and a
    ret z
    ld [de], a
    inc de
    jr FrontPutString

; LCD off: set b attribute bytes at map address hl to a. Keeps hl.
FrontSetAttrs::
    push hl
    push af
    ld a, 1
    ldh [rVBK], a
    pop af
.loop
    ld [hli], a
    dec b
    jr nz, .loop
    xor a
    ldh [rVBK], a
    pop hl
    ret

; hl (0-65535) -> wDigits: 5 ASCII digits, most significant first.
FrontToDecimal::
    ld de, wDigits
    ld bc, -10000
    call .digit
    ld bc, -1000
    call .digit
    ld bc, -100
    call .digit
    ld bc, -10
    call .digit
    ld a, l
    add '0'
    ld [de], a
    ret
.digit
    ld a, '0' - 1
.sub
    inc a
    add hl, bc
    jr c, .sub
    push af                     ; undo the last subtraction
    ld a, l
    sub c
    ld l, a
    ld a, h
    sbc b
    ld h, a
    pop af
    ld [de], a
    inc de
    ret

; Last b digits of wDigits -> de, right-aligned; leading zeros become c
; (except the last digit). de ends after the last digit.
FrontPutDigits::
    ld hl, wDigits + 5
    ld a, l
    sub b
    ld l, a
    jr nc, .noBorrow
    dec h
.noBorrow
.lead
    ld a, b
    cp 1
    jr z, .rest                 ; always print the last digit
    ld a, [hl]
    cp '0'
    jr nz, .rest
    ld a, c
    ld [de], a
    inc hl
    inc de
    dec b
    jr .lead
.rest
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .rest
    ret

; wDigits as a left-aligned number of at most b digits -> de.
FrontPutNumberLeft::
    ld hl, wDigits
    ld c, 5
.skip
    ld a, c
    cp 1
    jr z, .print
    ld a, [hl]
    cp '0'
    jr nz, .print
    inc hl
    dec c
    jr .skip
.print
    ld a, c                     ; c digits left; print at most b
    cp b
    jr c, .copy
    ld c, b
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    ret

; a = signed number (-99..99), de = cell after the last character: write it
; right-aligned with its sign ("+3", "-20", "0") ending at de - 1, clearing
; b cells in front of it first. de is kept.
FrontPutSigned::
    push de
    push af
    ld a, e                     ; clear b cells before de
    sub b
    ld l, a
    ld a, d
    sbc 0
    ld h, a
    ld a, ' '
    call FrontMemFillSmall
    pop af
    pop de
    push de
    ld c, '+'
    bit 7, a
    jr z, .positive
    cpl
    inc a
    ld c, '-'
.positive
    and a
    jr nz, .nonZero
    ld c, ' '                   ; 0 has no sign
.nonZero
    ld b, 0                     ; tens
.tens
    cp 10
    jr c, .ones
    sub 10
    inc b
    jr .tens
.ones
    dec de
    add '0'
    ld [de], a
    ld a, b
    and a
    jr z, .sign
    dec de
    add '0'
    ld [de], a
.sign
    dec de
    ld a, c
    ld [de], a
    pop de
    ret

; --- Memory ----------------------------------------------------------------------
; Copy bc bytes from hl to de.
FrontMemCopy::
    ld a, [hli]
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, FrontMemCopy
    ret

; Copy b bytes (1-256) from hl to de.
FrontMemCopySmall::
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, FrontMemCopySmall
    ret

; Fill bc bytes (>= 1) at hl with a.
FrontMemFill::
    ld d, a
.loop
    ld a, d
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ret

; Fill b bytes (1-256) at hl with a.
FrontMemFillSmall::
    ld [hli], a
    dec b
    jr nz, FrontMemFillSmall
    ret

; ============================================================================
; Row buffer (WRAMX bank 1, which the game never switches). 256-aligned:
; FrontRowCell adds the high byte only.
SECTION "Front end row buffer", WRAMX, ALIGN[8]
wRowTiles:: ds ROWBUF_BYTES
wRowAttrs:: ds ROWBUF_BYTES
ASSERT wRowAttrs == wRowTiles + ROWBUF_BYTES

SECTION "Front end WRAM", WRAM0
wRowsFirst::  db                ; screen row of the buffer's first row
wRowsVram::   dw                ; its map address
wRowsBlocks:: db                ; 16-byte GDMA blocks per copy (2 per row)
wRowsDirty::  db                ; 1 = copy at the next VBlank
wJoyHeld::    db
wJoyPressed:: db
wJoyPrev::    db
wRepeatTimer:: db
wDigits::     ds 5

; Kept across screens; cleared once at boot (FrontBootInit).
wFrontKeep:
wFrontDebugRecord::     db      ; test hook: nonzero = FrontReadRecord returns...
wFrontDebugRecordData:: ds SAVE_RECORD_SIZE ; ...this record
wMenuDebugCount::       db      ; test hook: >0 = list this many entries
wMenuDebugAll::         db      ; test hook: 1 = list every song of SongList
wMenuAlbum::            db      ; song select: the album listed (0 = ALL SONGS)
wTitleCursor::          db      ; 0 PLAY, 1 OPTIONS
wOptionsCursor::        db
wSettingsSaves::        db      ; +1 each time options called SaveWriteSettings
wResultSaves::          db      ; +1 each time results called SaveWriteResult
wResultSavedSong::      db      ; the song index it passed
wResultSavedDiff::      db      ; the difficulty it passed
wResultSavedRecord::    ds SAVE_RECORD_SIZE ; and the record it passed
wFrontKeepEnd:
