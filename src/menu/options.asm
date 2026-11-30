; Options (STATE_OPTIONS): audio/visual offset with a calibration test, and
; the scroll speed. API: docs/engine-contract.md ("Menu API", "Save API").
; Runs from the front end's ROMX bank via farcall.
;
; Layout (20x18; rows 4-17 are built in the row buffer):
;   rows 1-2  "OPTIONS" logo            row 3  lane icons     row 4  separator
;   row 5     OFFSET    < +3F >         row 6  +50MS (frames x 16.7 ms)
;   row 8     SPEED     <  5  >          row 10 CALIBRATE      row 12 BACK
;   row 14    calibration status; the beat marker (16x16 sprite) at cols 17-18
;   row 15    separator                 rows 16-17 hints
;
; Up/Down choose, Left/Right change, A on CALIBRATE starts the test, A on
; BACK or B leaves: SaveWriteSettings, then GoToTitle.
;
; Calibration: a click (AudioPlaySound SOUND_NONE, the driver's off sound)
; every CAL_BEAT frames, timed from hFrameCounter; the marker flashes with
; it. After CAL_COUNT_IN clicks the player taps A on the beat CAL_TAPS times.
; Each tap counts as (tap frame - nearest click frame); the result is the
; rounded average, clamped to the offset range. A keeps it, B discards it.
; Positive = the player is late, which is what wSettingOffset means.

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "song.inc"
INCLUDE "src/menu/front.inc"

DEF OPT_FIRST_ROW EQU 4
DEF OPT_ROWS      EQU 14        ; rows 4-17

DEF OPT_ITEM_OFFSET EQU 0
DEF OPT_ITEM_SPEED  EQU 1
DEF OPT_ITEM_CAL    EQU 2
DEF OPT_ITEM_BACK   EQU 3
DEF OPT_ITEMS       EQU 4

DEF OFFSET_MIN EQU -20
DEF OFFSET_MAX EQU 20
DEF SPEED_MIN  EQU 1
DEF SPEED_MAX  EQU 9

DEF CAL_BEAT    EQU 40          ; frames between clicks (~90 BPM): taps up to
                                ; +-20 frames off still find their own click
DEF CAL_COUNT_IN EQU 4          ; clicks before taps count
DEF CAL_TAPS    EQU 8
DEF CAL_FIRST   EQU 30          ; frames from the start to the first click
DEF CAL_FLASH   EQU 6           ; frames the marker lights up per click

DEF CAL_IDLE    EQU 0
DEF CAL_RUN     EQU 1
DEF CAL_RESULT  EQU 2

DEF NO_DIFF     EQU $80         ; wCalLastDiff before the first tap

    front_section

; LCD off, interrupts off: draw the options, turn the LCD on.
OptionsInit::
    call FrontLoadGfx
    ld hl, OptionsScreenTiles
    ld de, OptionsScreenAttrs
    call FrontDrawScreen
    xor a
    ld [wCalState], a
    ld a, [wOptionsCursor]
    cp OPT_ITEMS
    jr c, .cursorOk
    xor a
.cursorOk
    ld [wOptionsCursor], a
    ; settings from the save are trusted, but keep them in range anyway
    ld a, [wSettingOffset]
    call ClampOffset
    ld [wSettingOffset], a
    ld a, [wSettingSpeed]
    call ClampSpeed
    ld [wSettingSpeed], a

    ld a, OPT_FIRST_ROW
    ld b, OPT_ROWS
    call FrontRowsInit
    call BuildOptions
    call FrontRowsFlush
    call UpdateSprites
    ld a, FRONT_LCDC
    ldh [rLCDC], a
    ret

OptionsUpdate::
    call FrontReadJoypad
    xor a
    ld [wOptChanged], a
    ld a, [wCalState]
    cp CAL_RUN
    jr nz, .notRunning
    call CalUpdate
    jp .done
.notRunning
    cp CAL_RESULT
    jr nz, .idle
    ld a, [wJoyPressed]
    bit PADB_A, a
    jr z, .noKeep
    ld a, [wCalResult]
    ld [wSettingOffset], a
    ld a, SE_CONFIRM
    jr .closeResult
.noKeep
    bit PADB_B, a
    jr z, .done
    ld a, SE_BACK
.closeResult
    call AudioPlaySE
    xor a
    ld [wCalState], a
    call Changed
    jr .done

.idle
    ld a, [wJoyPressed]
    bit PADB_B, a
    jp nz, Leave
    bit PADB_A, a
    jr z, .noA
    ld a, [wOptionsCursor]
    cp OPT_ITEM_BACK
    jp z, Leave
    cp OPT_ITEM_CAL
    call z, CalStart
    jr .done
.noA
    ld b, PAD_UP | PAD_DOWN
    ld c, PAD_UP
    call FrontRepeat
    and a
    jr z, .noMove
    ld hl, wOptionsCursor
    add [hl]
    cp OPT_ITEMS
    jr c, .setCursor
    ld a, 0                     ; down from the last item: the first
    jr z, .setCursor
    ld a, OPT_ITEMS - 1         ; up from the first ($FF): the last
.setCursor
    ld [hl], a
    ASSERT SE_MOVE == 0
    xor a
    call AudioPlaySE
    call Changed
    jr .done
.noMove
    ld b, PAD_LEFT | PAD_RIGHT
    ld c, PAD_LEFT
    call FrontRepeat
    and a
    jr z, .done
    ld b, a
    ld a, [wOptionsCursor]
    cp OPT_ITEM_OFFSET
    jr nz, .notOffset
    ld a, [wSettingOffset]
    add b
    call ClampOffset
    ld hl, wSettingOffset
    call SetValue
    jr .done
.notOffset
    cp OPT_ITEM_SPEED
    jr nz, .done
    ld a, [wSettingSpeed]
    add b
    call ClampSpeed
    ld hl, wSettingSpeed
    call SetValue
.done
    ld a, [wOptChanged]
    and a
    jr z, .sprites
    xor a
    ld [wRowsDirty], a          ; VBlank must not copy a half-built buffer
    call BuildOptions
    call FrontRowsReady
.sprites
    jp UpdateSprites

OptionsVBlank::
    jp FrontRowsVBlank

Changed:
    ld a, 1
    ld [wOptChanged], a
    ret

; [hl] = a, with a sound if that changes it (it doesn't at its limit).
SetValue:
    cp [hl]
    ret z
    ld [hl], a
    ld a, SE_CHANGE
    call AudioPlaySE
    jr Changed

; Save the settings and go back to the title.
Leave:
    ld a, SE_BACK
    call AudioPlaySE
    ld hl, wSettingsSaves       ; test hook: count the saves
    inc [hl]
    call SaveWriteSettings
    jp GoToTitle

; a = signed offset -> clamped to OFFSET_MIN..OFFSET_MAX.
ClampOffset:
    bit 7, a
    jr nz, .negative
    cp OFFSET_MAX + 1
    ret c
    ld a, OFFSET_MAX
    ret
.negative
    cp LOW(OFFSET_MIN)
    ret nc
    ld a, LOW(OFFSET_MIN)
    ret

; a = speed -> clamped to SPEED_MIN..SPEED_MAX (0 and "negative" go up).
ClampSpeed:
    bit 7, a
    jr nz, .low
    cp SPEED_MIN
    jr c, .low
    cp SPEED_MAX + 1
    ret c
    ld a, SPEED_MAX
    ret
.low
    ld a, SPEED_MIN
    ret

; --- Calibration ---------------------------------------------------------------
CalStart:
    ld a, SE_CONFIRM            ; over before the first click (CAL_FIRST)
    call AudioPlaySE
    ld a, CAL_RUN
    ld [wCalState], a
    xor a
    ld [wCalBeats], a
    ld [wCalTaps], a
    ld [wCalSum], a
    ld [wCalSum + 1], a
    ld [wCalFlash], a
    ld a, NO_DIFF
    ld [wCalLastDiff], a
    ldh a, [hFrameCounter]
    add CAL_FIRST
    ld [wCalNext], a
    ldh a, [hFrameCounter + 1]
    adc 0
    ld [wCalNext + 1], a
    jp Changed

CalUpdate:
    ld a, [wJoyPressed]
    bit PADB_B, a
    jr z, .noCancel
    ld a, SE_BACK
    call AudioPlaySE
    xor a
    ld [wCalState], a
    jp Changed
.noCancel
    ld hl, wCalFlash
    ld a, [hl]
    and a
    jr z, .noFlash
    dec [hl]
.noFlash
    ; hl = now - next click; a click is due when it is >= 0
    call FramesSinceNext
    bit 7, h
    jr nz, .noClick
    ld a, SOUND_NONE
    call AudioPlaySound         ; ROM0: maps the driver's bank and ours back
    ld hl, wCalNext
    ld a, [hli]
    ld [wCalLast], a
    ld c, a
    ld a, [hld]
    ld [wCalLast + 1], a
    ld b, a
    ld a, c
    add CAL_BEAT
    ld [hli], a
    ld a, b
    adc 0
    ld [hl], a
    ld a, CAL_FLASH
    ld [wCalFlash], a
    ld hl, wCalBeats
    ld a, [hl]
    inc a
    jr z, .clicked              ; saturate at 255
    ld [hl], a
.clicked
    call Changed
.noClick
    ld a, [wJoyPressed]
    bit PADB_A, a
    ret z
    ld a, [wCalBeats]
    cp CAL_COUNT_IN
    ret c                       ; still counting in
    ; d1 = now - last click, d2 = next click - now (d1 + d2 = CAL_BEAT)
    ldh a, [hFrameCounter]
    ld hl, wCalLast
    sub [hl]                    ; d1 < CAL_BEAT: the low byte is enough
    cp CAL_BEAT / 2 + 1
    jr c, .haveDiff             ; nearer to (or as near as) the last click
    sub CAL_BEAT                ; nearer to the next: -(d2)
.haveDiff
    ld [wCalLastDiff], a
    ld c, a                     ; sign-extend into bc and add to the sum
    ld b, 0
    bit 7, a
    jr z, .positive
    dec b
.positive
    ld hl, wCalSum
    ld a, [hl]
    add c
    ld [hli], a
    ld a, [hl]
    adc b
    ld [hl], a
    call Changed
    ld hl, wCalTaps
    inc [hl]
    ld a, [hl]
    cp CAL_TAPS
    ret c
    ; done: result = round(sum / 8)
    ASSERT CAL_TAPS == 8
    ld hl, wCalSum
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld bc, CAL_TAPS / 2
    add hl, bc
    REPT 3
        sra h
        rr l
    ENDR
    ld a, l
    call ClampOffset
    ld [wCalResult], a
    ld a, CAL_RESULT
    ld [wCalState], a
    ret

; -> hl = hFrameCounter - wCalNext (16-bit, signed)
FramesSinceNext:
    ld hl, wCalNext
    ldh a, [hFrameCounter]
    sub [hl]
    ld c, a
    inc hl
    ldh a, [hFrameCounter + 1]
    sbc [hl]
    ld h, a
    ld l, c
    ret

; --- Drawing -----------------------------------------------------------------------
; Sprite 0: cursor; sprites 1-4: the beat marker while calibrating.
UpdateSprites:
    ld a, [wOptionsCursor]
    ld e, a
    ld d, 0
    ld hl, ItemRows
    add hl, de
    ld a, [hl]
    add a
    add a
    add a
    add 16
    ld b, a
    ld c, 8 + 4
    call PutCursorSprite

    ld hl, wShadowOAM + 4
    ld a, [wCalState]
    cp CAL_RUN
    ld b, 0                     ; y = 0: hidden
    jr nz, .marker
    ld b, (OPT_STATUS_ROW - 1) * 8 + 16
.marker
    ld a, [wCalFlash]
    and a
    ld d, OPAL_BEAT_OFF
    jr z, .pal
    ld d, OPAL_BEAT_ON
.pal
    ld c, OPT_MARKER_COL * 8 + 8
    ld e, T_BEAT_TOP
    call .sprite
    ld e, T_BEAT_BOTTOM
    ld a, b
    add 8
    ld b, a
    call .sprite
    ld a, b
    sub 8
    ld b, a
    ld c, OPT_MARKER_COL * 8 + 16
    ld a, d
    or OAMF_XFLIP
    ld d, a
    ld e, T_BEAT_TOP
    call .sprite
    ld e, T_BEAT_BOTTOM
    ld a, b
    add 8
    ld b, a
    ; fall through
; hl = OAM entry, b = y, c = x, e = tile, d = attributes
.sprite
    ld a, b
    and a
    jr nz, .visible
    xor a                       ; hidden: y 0
.visible
    ld [hli], a
    ld a, c
    ld [hli], a
    ld a, e
    ld [hli], a
    ld a, d
    ld [hli], a
    ret

ItemRows:
    db OPT_OFFSET_ROW, OPT_SPEED_ROW, OPT_CAL_ROW, OPT_BACK_ROW

; Rebuild rows 4-17 of the row buffer.
BuildOptions:
    ld a, OPT_FIRST_ROW
    ld b, OPT_ROWS
    call FrontRowsInit
    ld a, OPT_FIRST_ROW
    ld bc, T_SEP << 8 | PAL_TEXT
    call FrontRowClear
    ld a, OPT_STATUS_ROW + 1
    ld bc, T_SEP << 8 | PAL_TEXT
    call FrontRowClear
    ld a, 16
    ld bc, T_BLANK << 8 | PAL_BAND
    call FrontRowClear
    ld a, 17
    ld bc, T_BLANK << 8 | PAL_BAND
    call FrontRowClear

    ; highlight the selected item (OFFSET: both of its rows)
    ld a, [wOptionsCursor]
    ld e, a
    ld d, 0
    ld hl, ItemRows
    add hl, de
    ld a, [hl]
    push af
    ld b, PAL_SEL
    call FrontRowAttr
    pop af
    cp OPT_OFFSET_ROW
    jr nz, .labels
    inc a
    ld b, PAL_SEL
    call FrontRowAttr
.labels
    ld a, OPT_OFFSET_ROW
    ld hl, StrOffset
    call PutLabel
    ld a, OPT_SPEED_ROW
    ld hl, StrSpeed
    call PutLabel
    ld a, OPT_CAL_ROW
    ld hl, StrCalibrate
    call PutLabel
    ld a, OPT_BACK_ROW
    ld hl, StrBack
    call PutLabel

    ; OFFSET value: "+3F", the ms line under it
    ld a, OPT_OFFSET_ROW
    ld c, OPT_VALUE_END + 1
    call FrontRowCell
    ld d, h
    ld e, l
    ld a, [wSettingOffset]
    ld b, 3
    call FrontPutSigned
    ld a, 'F'
    ld [de], a
    ld a, OPT_OFFSET_ROW + 1
    ld c, OPT_VALUE_END + 1
    call FrontRowCell
    ld a, [wSettingOffset]
    call PutMs
    ld a, OPT_OFFSET_ROW + 1    ; the ms line is dim (bank 1 font)
    ld c, OPT_LT_COL
    call FrontRowCell
    ld de, ROWBUF_BYTES
    add hl, de
    ld b, OPT_GT_COL - OPT_LT_COL + 1
.dim
    set 3, [hl]                 ; ATTR_BANK1
    inc hl
    dec b
    jr nz, .dim
    ASSERT ATTR_BANK1 == 1 << 3

    ; SPEED value
    ld a, OPT_SPEED_ROW
    ld c, OPT_VALUE_END
    call FrontRowCell
    ld a, [wSettingSpeed]
    add '0'
    ld [hl], a

    ; arrows around the selected value
    ld a, [wOptionsCursor]
    cp OPT_ITEM_CAL
    jr nc, .noArrows
    ld e, a
    ld d, 0
    ld hl, ItemRows
    add hl, de
    ld a, [hl]
    push af
    ld c, OPT_LT_COL
    call FrontRowCell
    ld [hl], '<'
    pop af
    ld c, OPT_GT_COL
    call FrontRowCell
    ld [hl], '>'
.noArrows

    ; status line + hints
    ld a, [wCalState]
    cp CAL_RUN
    jr z, .running
    cp CAL_RESULT
    jr z, .result
    ld a, 16
    ld c, 1
    ld hl, StrHintMove
    call PutText
    ld a, 17
    ld c, 1
    ld hl, StrHintOk
    jp PutText

.running
    ld a, 16
    ld c, 1
    ld hl, StrHintTap
    call PutText
    ld a, 17
    ld c, 1
    ld hl, StrHintCancel
    call PutText
    ld a, [wCalBeats]
    cp CAL_COUNT_IN
    jr nc, .tapping
    ld a, OPT_STATUS_ROW
    ld c, OPT_LABEL_COL
    ld hl, StrListen
    call PutText                ; de = after "LISTEN "
    ld a, [wCalBeats]
    ld b, a
    ld a, CAL_COUNT_IN + '0'
    sub b
    ld [de], a
    ret
.tapping
    ld a, OPT_STATUS_ROW
    ld c, OPT_LABEL_COL
    ld hl, StrTap
    call PutText                ; "TAP "
    ld a, [wCalTaps]
    add '0'
    ld [de], a
    inc de
    ld a, '/'
    ld [de], a
    inc de
    ld a, CAL_TAPS + '0'
    ld [de], a
    ld a, [wCalLastDiff]
    cp NO_DIFF
    ret z
    ld b, a
    ld a, OPT_STATUS_ROW        ; last tap: "+2F"
    ld c, 13
    call FrontRowCell
    ld d, h
    ld e, l
    ld a, b
    ld b, 3
    call FrontPutSigned
    ld a, 'F'
    ld [de], a
    ret

.result
    ld a, 16
    ld c, 1
    ld hl, StrHintKeep
    call PutText
    ld a, OPT_STATUS_ROW
    ld c, OPT_LABEL_COL
    ld hl, StrResult
    call PutText                ; "RESULT "
    ld a, OPT_STATUS_ROW        ; "RESULT +3F  +50MS"
    ld c, 11
    call FrontRowCell
    ld d, h
    ld e, l
    ld a, [wCalResult]
    ld b, 3
    call FrontPutSigned
    ld a, 'F'
    ld [de], a
    ld a, OPT_STATUS_ROW
    ld c, 16
    call FrontRowCell
    ld a, [wCalResult]
    call PutMs
    ld a, OPT_STATUS_ROW
    ld b, PAL_GOLD
    jp FrontRowAttr

; a = row, hl = label: at the label column.
PutLabel:
    ld c, OPT_LABEL_COL
    ; fall through
; a = row, c = column, hl = 0-terminated text -> de = after it.
PutText:
    push hl
    call FrontRowCell
    ld d, h
    ld e, l
    pop hl
    jp FrontPutString

; a = signed frames, hl = cell after the number: "+50MS" with the number
; right-aligned before hl (up to "+335"), "MS" from hl on.
; ms = round(|frames| * 16.75), close to 1000 / 59.7275 = 16.74.
PutMs:
    ld c, '+'
    bit 7, a
    jr z, .positive
    cpl
    inc a
    ld c, '-'
.positive
    and a
    jr nz, .sign
    ld c, ' '
.sign
    push hl
    push bc
    ld l, a
    ld h, 0
    ld e, l
    ld d, h
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl                  ; * 64
    add hl, de
    add hl, de
    add hl, de                  ; * 67
    inc hl
    inc hl
    srl h
    rr l
    srl h
    rr l                        ; (n * 67 + 2) / 4
    call FrontToDecimal
    pop bc
    pop de                      ; de = cell after the number
    push de
    push bc
    dec de
    dec de
    dec de                      ; 3 digits
    ld b, 3
    ld c, ' '
    call FrontPutDigits
    pop bc
    pop hl                      ; hl = cell after the number
    ld a, 'M'
    ld [hli], a
    ld [hl], 'S'
    dec hl
    ; sign right before the first digit
.find
    dec hl
    ld a, [hl]
    sub '0'
    cp 10
    jr c, .find
    ld [hl], c
    ret

StrOffset:     db "OFFSET", 0
StrSpeed:      db "SPEED", 0
StrCalibrate:  db "CALIBRATE", 0
StrBack:       db "BACK", 0
StrListen:     db "LISTEN ", 0
StrTap:        db "TAP ", 0
StrResult:     db "RESULT", 0
StrHintMove:   db T_ARROW_UP, T_ARROW_DOWN, ":MOVE  <>:CHANGE", 0
StrHintOk:     db "A:OK  B:BACK", 0
StrHintTap:    db "TAP A ON THE BEAT", 0
StrHintCancel: db "B:CANCEL", 0
StrHintKeep:   db "A:KEEP  B:DISCARD", 0

SECTION "Options WRAM", WRAM0
wOptChanged:   db               ; rebuild the rows this frame
wCalState::    db               ; CAL_IDLE / CAL_RUN / CAL_RESULT
wCalBeats::    db               ; clicks so far (saturates at 255)
wCalTaps::     db               ; taps counted
wCalSum::      dw               ; signed sum of tap differences
wCalLastDiff:: db               ; last tap's difference (signed), $80 = none
wCalResult::   db               ; rounded average (signed)
wCalFlash:     db               ; frames the marker stays lit
wCalLast::     dw               ; hFrameCounter of the last click
wCalNext::     dw               ; hFrameCounter of the next click
