; Save data in battery-backed cartridge RAM (MBC5, 8 KiB, bank 0).
; API: docs/engine-contract.md ("Save API").
;
; SRAM map
; --------
;   $A000  copy A (the live copy)          SB_SIZE bytes
;   $A400  copy B (backup of the last good A)
;
; Each copy ("block"):
;   +0   "RSAV" magic, +4 format version (SAVE_VERSION)
;   +5   offset setting (signed frames), +6 speed setting (1-9),
;   +7   difficulty chosen on the song select + 1 (0 = NORMAL)
;   +8   clock (dw): +1 for every stored result; slot stamps come from it
;   +10  commits (dw): +1 for every write of the block
;   +12  4 bytes reserved (0)
;   +16  SAVE_SLOTS song slots of SLOT_SIZE bytes:
;          +0 song ID (dw, 0 = empty slot), +2 the record (wSaveRecord
;          layout: score BCD x4, rank, flags, plays dw), +10 stamp (dw)
;   then the checksum (dw) of everything before it.
;
; Song IDs: CRC-16/CCITT (poly $1021, init $FFFF, MSB first) over the song
; header's title (16 bytes), BPM (dw) and length (dw), then, for an EASY or
; HARD chart, the difficulty (1 byte, DIFF_*); an ID of 0 becomes 1. So a
; record follows its song when songs are added or reordered, each chart has
; its own, and a NORMAL chart's ID is the song's alone.
;
; Robustness: a write changes copy A in place, then stores A's checksum
; (last), then copies A over B. At boot: A valid -> B := A; A bad, B valid ->
; A := B (a write cut off by a power loss is lost, nothing else); both bad
; (or an empty/garbage SRAM, or another format version) -> a fresh save
; (offset 0, speed 5, no records) in both copies.
;
; Full table: a new song takes an empty slot; with none left it takes the slot
; written longest ago (largest clock - stamp), i.e. least recently played.
;
; SRAM is enabled only inside these routines and disabled before they return.

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "song.inc"

DEF SPEED_DEFAULT EQU 5         ; scroll speed setting 1-9 (5 = the default)
DEF SPEED_MAX     EQU 9
DEF OFFSET_LIMIT  EQU 20        ; offset setting -20..+20 frames
DEF SAVE_VERSION  EQU 1
DEF SAVE_SLOTS    EQU 64

RSRESET
DEF SLOT_ID       RW 1
DEF SLOT_REC      RB SAVE_RECORD_SIZE
DEF SLOT_STAMP    RW 1
DEF SLOT_SIZE     RB 0

RSRESET
DEF SB_MAGIC      RB 4
DEF SB_VERSION    RB 1
DEF SB_OFFSET     RB 1
DEF SB_SPEED      RB 1
DEF SB_DIFF       RB 1          ; wDifficulty + 1, 0 = DIFF_NORMAL
DEF SB_CLOCK      RW 1
DEF SB_COMMITS    RW 1
DEF SB_RESERVED   RB 4
DEF SB_SLOTS      RB SAVE_SLOTS * SLOT_SIZE
DEF SB_DATA_SIZE  RB 0          ; the checksum covers bytes 0 .. here - 1
DEF SB_SUM        RW 1
DEF SB_SIZE       RB 0

DEF SAVE_A        EQU _SRAM
DEF SAVE_B        EQU _SRAM + $400
ASSERT SB_SIZE <= $400
ASSERT SAVE_RECORD_SIZE == 8 && SAVEREC_SCORE == 0 && SAVEREC_RANK == 4
ASSERT SAVEREC_FLAGS == SAVEREC_RANK + 1 && SAVEREC_PLAYS == SAVEREC_FLAGS + 1

; Values of wSaveStatus (what SaveInit found)
DEF SAVESTAT_OK       EQU 0     ; copy A was good
DEF SAVESTAT_RESTORED EQU 1     ; copy A was bad, restored from copy B
DEF SAVESTAT_FRESH    EQU 2     ; nothing usable: a fresh save was written

SECTION "Save", ROM0

SaveMagic:
    db "RSAV", SAVE_VERSION
.end

; Boot: check the save, repair or reset it, load the settings.
SaveInit::
    xor a
    ld [wSaveCommits], a
    call SramOn
    ld hl, SAVE_A
    call BlockValid
    jr nz, .aBad
    ld hl, SAVE_A               ; A good: refresh the backup
    ld de, SAVE_B
    ld a, SAVESTAT_OK
    jr .copy
.aBad
    ld hl, SAVE_B
    call BlockValid
    jr nz, .fresh
    ld hl, SAVE_B
    ld de, SAVE_A
    ld a, SAVESTAT_RESTORED
.copy
    ld [wSaveStatus], a
    ld bc, SB_SIZE
    call CopyBytes
    jr .load
.fresh
    call FreshSave
    ld a, SAVESTAT_FRESH
    ld [wSaveStatus], a
.load
    ld a, [SAVE_A + SB_OFFSET]
    ld [wSettingOffset], a
    ld a, [SAVE_A + SB_SPEED]
    ld [wSettingSpeed], a
    ld a, [SAVE_A + SB_DIFF]
    dec a
    cp NUM_DIFFS
    jr c, .diff
    ld a, DIFF_NORMAL           ; 0 or out of range
.diff
    ld [wDifficulty], a
    call SanitizeSettings
    jr SramOff

; a = SongList index, c = difficulty (DIFF_*) -> wSaveRecord = the best
; result on that chart (rank $FF and zeros if it was never played).
SaveReadRecord::
    call SongId
    call SramOn
    call FindSlot
    jr nz, .none
    inc hl
    inc hl                      ; SLOT_REC
    ld de, wSaveRecord
    ld bc, SAVE_RECORD_SIZE
    call CopyBytes
    jr SramOff
.none
    ld hl, wSaveRecord
    ld b, SAVE_RECORD_SIZE
    xor a
.clear
    ld [hli], a
    dec b
    jr nz, .clear
    dec a
    ld [wSaveRecord + SAVEREC_RANK], a
    ; fall through
SramOff:
    ld a, CART_SRAM_DISABLE
    ld [rRAMG], a
    ret

SramOn:
    ld a, CART_SRAM_ENABLE
    ld [rRAMG], a
    xor a
    ld [rRAMB], a
    ret

; Store wSettingOffset / wSettingSpeed (out-of-range values: the defaults).
SaveWriteSettings::
    call SanitizeSettings
    call SramOn
    ld a, [wSettingOffset]
    ld [SAVE_A + SB_OFFSET], a
    ld a, [wSettingSpeed]
    ld [SAVE_A + SB_SPEED], a
    call Commit
    jr SramOff

; a = SongList index, c = difficulty; wSaveRecord = the result just played
; (left unchanged). Keeps the best score (BCD) and the best rank (lowest),
; ORs the flags, plays + 1 (stops at 65535). Also stores wDifficulty.
SaveWriteResult::
    call SongId
    ld a, e
    ld [wSaveId], a
    ld a, d
    ld [wSaveId + 1], a
    call SramOn
    call FindSlot
    jr z, .found
    call PickSlot               ; new song: take a slot, clear it
    push hl
    ld a, [wSaveId]
    ld [hli], a
    ld a, [wSaveId + 1]
    ld [hli], a
    xor a
    ld b, SLOT_SIZE - 2
.clear
    ld [hli], a
    dec b
    jr nz, .clear
    pop hl
    push hl
    ld de, SLOT_REC + SAVEREC_RANK
    add hl, de
    ld [hl], $FF
    pop hl
.found
    push hl
    ; score: compare from the most significant BCD byte
    ld de, SLOT_REC + SAVEREC_SCORE + 3
    add hl, de
    ld de, wSaveRecord + SAVEREC_SCORE + 3
    ld b, 4
.cmp
    ld a, [de]
    cp [hl]
    jr c, .scoreDone            ; new < stored
    jr nz, .newBest             ; new > stored
    dec de
    dec hl
    dec b
    jr nz, .cmp
    jr .scoreDone               ; equal
.newBest
    pop hl
    push hl
    ld de, SLOT_REC + SAVEREC_SCORE
    add hl, de
    ld d, h
    ld e, l
    ld hl, wSaveRecord + SAVEREC_SCORE
    ld bc, 4
    call CopyBytes
.scoreDone
    pop hl
    ld de, SLOT_REC + SAVEREC_RANK
    add hl, de
    ld a, [wSaveRecord + SAVEREC_RANK]
    cp [hl]
    jr nc, .rankKept
    ld [hl], a
.rankKept
    inc hl                      ; flags
    ld a, [wSaveRecord + SAVEREC_FLAGS]
    or [hl]
    ld [hl], a
    inc hl                      ; plays
    ld e, [hl]
    inc hl
    ld d, [hl]
    inc de
    ld a, d
    or e
    jr nz, .plays
    dec de
.plays
    ld [hl], d
    dec hl
    ld [hl], e
    inc hl
    inc hl                      ; SLOT_STAMP
    ld a, [SAVE_A + SB_CLOCK]   ; stamp = ++clock
    ld e, a
    ld a, [SAVE_A + SB_CLOCK + 1]
    ld d, a
    inc de
    ld a, e
    ld [SAVE_A + SB_CLOCK], a
    ld [hli], a
    ld a, d
    ld [SAVE_A + SB_CLOCK + 1], a
    ld [hl], a
    ld a, [wDifficulty]
    inc a
    ld [SAVE_A + SB_DIFF], a
    call Commit
    jp SramOff

; --- Helpers (SRAM enabled) ---------------------------------------------------

; Out-of-range settings in WRAM -> the defaults.
SanitizeSettings:
    ld a, [wSettingOffset]
    add OFFSET_LIMIT
    cp OFFSET_LIMIT * 2 + 1
    jr c, .offsetOk
    xor a
    ld [wSettingOffset], a
.offsetOk
    ld a, [wSettingSpeed]
    dec a
    cp SPEED_MAX
    ret c
    ld a, SPEED_DEFAULT
    ld [wSettingSpeed], a
    ret

; Copy A is complete: count the write, store its checksum (last), back it up.
Commit:
    ld hl, SAVE_A + SB_COMMITS
    inc [hl]
    jr nz, .counted
    inc hl
    inc [hl]
.counted
    ld hl, SAVE_A
    call Checksum
    ld a, e
    ld [hli], a
    ld [hl], d
    ld hl, SAVE_A
    ld de, SAVE_B
    ld bc, SB_SIZE
    call CopyBytes
    ld hl, wSaveCommits
    inc [hl]
    ret

; Write a fresh save (default settings, no records) to both copies.
FreshSave:
    ld hl, SAVE_A
    ld bc, SB_SIZE
.clear
    xor a
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, .clear
    ld hl, SaveMagic
    ld de, SAVE_A
    ld bc, SaveMagic.end - SaveMagic
    call CopyBytes
    ld a, SPEED_DEFAULT
    ld [SAVE_A + SB_SPEED], a
    jr Commit

; hl = block -> z if its magic, version and checksum are right.
BlockValid:
    push hl
    ld de, SaveMagic
    ld b, SaveMagic.end - SaveMagic
.magic
    ld a, [de]
    cp [hl]
    jr nz, .bad
    inc de
    inc hl
    dec b
    jr nz, .magic
    pop hl
    call Checksum               ; hl -> stored checksum
    ld a, [hli]
    cp e
    ret nz
    ld a, [hl]
    cp d
    ret
.bad
    pop hl
    ret

; hl = block -> de = checksum of its SB_DATA_SIZE data bytes, hl = SB_SUM.
; Fletcher-style: e = running sum, d = sum of the running sums (mod 256).
Checksum:
    ld bc, SB_DATA_SIZE
    ld de, $A55A
.loop
    ld a, [hli]
    add e
    ld e, a
    add d
    ld d, a
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ret

; de = song ID -> z and hl = its slot in copy A, or nz if it has none.
FindSlot:
    ld hl, SAVE_A + SB_SLOTS
    ld b, SAVE_SLOTS
.loop
    ld a, [hli]
    cp e
    jr nz, .next
    ld a, [hl]
    cp d
    jr nz, .next
    dec hl
    ret                         ; z
.next
    ld a, l
    add SLOT_SIZE - 1
    ld l, a
    adc h
    sub l
    ld h, a
    dec b
    jr nz, .loop
    inc b                       ; nz
    ret

; -> hl = the slot for a new song: the first empty one, else the one written
; longest ago.
PickSlot:
    ld a, [SAVE_A + SB_CLOCK]
    ld [wSaveClock], a
    ld a, [SAVE_A + SB_CLOCK + 1]
    ld [wSaveClock + 1], a
    xor a
    ld [wSaveAge], a
    ld [wSaveAge + 1], a
    ld hl, SAVE_A + SB_SLOTS
    ld a, l
    ld [wSaveBest], a
    ld a, h
    ld [wSaveBest + 1], a
    ld b, SAVE_SLOTS
.loop
    ld a, [hli]
    or [hl]
    dec hl
    ret z                       ; empty
    push hl
    ld de, SLOT_STAMP
    add hl, de
    ld a, [wSaveClock]          ; de = age = clock - stamp
    sub [hl]
    ld e, a
    inc hl
    ld a, [wSaveClock + 1]
    sbc [hl]
    ld d, a
    ld a, [wSaveAge]            ; older than the best so far?
    sub e
    ld a, [wSaveAge + 1]
    sbc d
    pop hl
    jr nc, .next
    ld a, e
    ld [wSaveAge], a
    ld a, d
    ld [wSaveAge + 1], a
    ld a, l
    ld [wSaveBest], a
    ld a, h
    ld [wSaveBest + 1], a
.next
    ld de, SLOT_SIZE
    add hl, de
    dec b
    jr nz, .loop
    ld a, [wSaveBest]
    ld l, a
    ld a, [wSaveBest + 1]
    ld h, a
    ret

; Copy bc bytes from hl to de.
CopyBytes:
    ld a, [hli]
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, CopyBytes
    ret

; a = SongList index, c = difficulty -> de = song ID (CRC-16 of title, BPM,
; length and, unless NORMAL, the difficulty; never 0).
; Maps the song's bank to read the header and maps the previous bank again.
SongId:
    ld b, a
    ldh a, [hCurROMBank]
    push af
    push bc                     ; c = difficulty
    ld a, b
    call SongHeader             ; hl = header
    push hl
    ld de, SONGHDR_TITLE
    add hl, de
    ld bc, $FFFF
    ld e, 16 + 2                ; title, then BPM right after it
    ASSERT SONGHDR_BPM == SONGHDR_TITLE + 16
    call CrcBytes
    pop hl
    ld de, SONGHDR_LENGTH
    add hl, de
    ld e, 2
    call CrcBytes
    pop hl                      ; l = difficulty
    ld a, l
    cp DIFF_NORMAL
    jr z, .crcDone              ; NORMAL: the song's ID alone
    ld hl, DiffBytes
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld e, 1
    call CrcBytes
.crcDone
    pop af
    rombank
    ld a, b
    or c
    jr nz, .nonZero
    inc c
.nonZero
    ld d, b
    ld e, c
    ret

DiffBytes: db DIFF_EASY, DIFF_NORMAL, DIFF_HARD   ; CRC input for SongId

; bc = CRC, hl = data, e = byte count (1-255) -> bc updated, hl advanced.
CrcBytes:
    ld a, [hli]
    xor b
    ld b, a
    ld d, 8
.bit
    sla c
    rl b
    jr nc, .noXor
    ld a, b
    xor $10
    ld b, a
    ld a, c
    xor $21
    ld c, a
.noXor
    dec d
    jr nz, .bit
    dec e
    jr nz, CrcBytes
    ret

SECTION "Save WRAM", WRAM0
wSettingOffset:: db     ; signed frames: judge/draw against wSongFrame - this
wSettingSpeed::  db     ; scroll speed setting 1-9
wSaveRecord::    ds SAVE_RECORD_SIZE
wSaveStatus::    db     ; test export: SAVESTAT_* found by SaveInit
wSaveCommits::   db     ; test export: block writes since boot
wSaveId:         dw
wSaveClock:      dw
wSaveBest:       dw
wSaveAge:        dw
