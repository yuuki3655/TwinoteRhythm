; Core: reset, interrupt vectors, game flow (screen states), frame order,
; shared OAM. The other modules plug in through the routines described in
; docs/engine-contract.md.

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "song.inc"

; --- Interrupt vectors -------------------------------------------------
SECTION "VBlank vector", ROM0[$40]
    jp VBlankHandler

SECTION "STAT vector", ROM0[$48]
    jp StatHandler

; --- Cartridge header (filled in by rgbfix) ----------------------------
SECTION "Header", ROM0[$100]
    nop
    jp Start
    ds $150 - @, 0

; --- Boot ---------------------------------------------------------------
SECTION "Start", ROM0
Start:
    di
    ld sp, wStackTop

    call EnableDoubleSpeed
    call LCDOff

    ; Clear VRAM bank 0 and 1.
    ld a, 1
    ldh [rVBK], a
    call ClearVRAM
    xor a
    ldh [rVBK], a
    call ClearVRAM

    xor a
    ldh [hFrameCounter], a
    ldh [hFrameCounter + 1], a
    ldh [hVBlankDone], a
    ld [wDebugStartSong], a
    ld [wCurrentSong], a
    ld [wSongStarts], a
    ld a, DIFF_NORMAL
    ld [wPlayDiff], a           ; (wDifficulty: SaveInit)
    ld a, 1
    rombank

    xor a
    ld [wPending], a
    ld [wDebugGoTo], a

    call CopyOAMDMARoutine
    call ClearShadowOAM
    call AudioInit
    call SaveInit                ; settings and records from cartridge RAM

    ld a, IEF_VBLANK | IEF_STAT
    ldh [rIE], a
    call DoTitle                 ; turns the LCD on, enables interrupts

; Wait for a VBlank, unless one already came while the last Update was still
; running: then go on at once. (Halting first would wake at the next
; interrupt, the play screen's LYC split near the bottom, and keep every
; following frame starting there, a few lines before VBlank.)
MainLoop:
    di                          ; no VBlank between the check and the halt
    ldh a, [hVBlankDone]
    and a
    jr nz, .frame
    ei                          ; takes effect after the halt starts: an
    halt                        ; interrupt pending since the di wakes it
    jr MainLoop
.frame
    ei
    xor a
    ldh [hVBlankDone], a

    ld a, [wDebugStartSong]     ; tests write song index + 1 here
    and a
    jr z, .noDebugSong
    dec a
    push af
    xor a
    ld [wDebugStartSong], a
    pop af
    call GoToPlay
    call DoPending
    jr MainLoop
.noDebugSong
    ld a, [wDebugGoTo]          ; tests write state + 1 here
    and a
    jr z, .noDebugGoTo
    ld [wPending], a
    xor a
    ld [wDebugGoTo], a
    call DoPending
    jr MainLoop
.noDebugGoTo

    ldh a, [hGameState]
    cp STATE_PLAY
    jr z, .play
    cp STATE_RESULTS
    jr z, .results
    cp STATE_TITLE
    jr z, .title
    cp STATE_OPTIONS
    jr z, .options
    call AudioAutoUpdate        ; the preview's note sounds and auto notes
    farcall MenuUpdate
    jr .done
.play
    call PlayfieldUpdate        ; reads the joypad first
    call AudioAutoUpdate        ; auto notes
    ld a, [wPending]            ; the playfield may have asked for a new screen
    and a
    jr nz, .done
    call SceneUpdate
    jr .done
.results
    farcall ResultsUpdate
    jr .done
.title
    farcall TitleUpdate
    jr .done
.options
    farcall OptionsUpdate
.done
    call DoPending
    jp MainLoop

; --- Game flow ------------------------------------------------------------
; Screen changes are REQUESTS: GoToX only records which screen comes next and
; returns. The main loop performs it right after the current Update routine
; has returned (so banked code never returns into a bank that went away).

GoToSongSelect::
    ld a, STATE_MENU + 1
    ld [wPending], a
    ret

GoToResults::
    ld a, STATE_RESULTS + 1
    ld [wPending], a
    ret

GoToTitle::
    ld a, STATE_TITLE + 1
    ld [wPending], a
    ret

GoToOptions::
    ld a, STATE_OPTIONS + 1
    ld [wPending], a
    ret

; a = SongList index. Also used for Retry.
GoToPlay::
    ld [wPendingSong], a
    ld a, STATE_PLAY + 1
    ld [wPending], a
    ret

; Perform a pending screen change, if any.
DoPending:
    ld a, [wPending]
    and a
    ret z
    ld b, a
    xor a
    ld [wPending], a
    ld a, b
    dec a
    cp STATE_PLAY
    jr z, .play
    cp STATE_RESULTS
    jp z, DoResults
    cp STATE_TITLE
    jp z, DoTitle
    cp STATE_OPTIONS
    jp z, DoOptions
    jr DoSongSelect
.play
    ld a, [wPendingSong]
    jp DoPlay

; Song select. MenuInit loads its screen and turns the LCD on.
DoSongSelect:
    di
    call AudioStopSong
    call LCDOff
    call ClearShadowOAM
    ld a, STATE_MENU
    ldh [hGameState], a
    farcall MenuInit
    jp EndTransition

; Results of the song just played. ResultsInit turns the LCD on.
DoResults:
    di
    call AudioStopSong
    call LCDOff
    call ClearShadowOAM
    ld a, STATE_RESULTS
    ldh [hGameState], a
    farcall ResultsInit
    jp EndTransition

; Title screen. TitleInit turns the LCD on.
DoTitle:
    di
    call AudioStopSong
    call LCDOff
    call ClearShadowOAM
    ld a, STATE_TITLE
    ldh [hGameState], a
    farcall TitleInit
    jp EndTransition

; Options. OptionsInit turns the LCD on.
DoOptions:
    di
    call AudioStopSong
    call LCDOff
    call ClearShadowOAM
    ld a, STATE_OPTIONS
    ldh [hGameState], a
    farcall OptionsInit
    jp EndTransition

; Play song A (index in SongList).
DoPlay:
    di
    ld [wCurrentSong], a
    call AudioStopSong
    call LCDOff
    call ClearShadowOAM
    ld a, [wCurrentSong]
    call SongHeader             ; maps the bank, hl = header
    ld a, [wDifficulty]
    call SongChart              ; keeps hl
    ld [wPlayDiff], a           ; the chart that plays (PlayfieldStartSong)
    push hl
    farcall PlayfieldInit       ; turns the LCD on
    ldh a, [rLCDC]
    push af
    call LCDOff
    pop af
    pop hl
    push hl
    push af
    call SceneInit              ; LCD off, hl = header: scene tiles, palettes, box map
    pop af
    ldh [rLCDC], a              ; the playfield's LCDC
    ld a, STATE_PLAY
    ldh [hGameState], a
    pop hl
    push hl
    call PlayfieldStartSong     ; may blank the screen and re-enable interrupts
    pop hl
    push hl
    call SceneStartSong
    pop hl
    call AudioStartSong
    ld hl, wSongStarts
    inc [hl]
    ; fall through
EndTransition:
    xor a
    ldh [rIF], a
    ldh [hVBlankDone], a
    ei
    ret

; A = index in SongList -> song bank mapped, hl = song header.
SongHeader::
    ld l, a
    ld h, 0
    ld e, l
    ld d, h
    add hl, hl
    add hl, de                  ; hl = index * 3
    ld de, SongList + 1
    add hl, de
    ld a, [hli]                 ; bank
    rombank
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ret

; a = SongList index, de = destination: copy the song's header
; (SONGHDR_SIZEOF bytes) to RAM. Callable from banked code.
SongReadHeader::
    ld b, a
    ldh a, [hCurROMBank]
    push af
    ld a, b
    push de
    call SongHeader
    pop de
    ld b, SONGHDR_SIZEOF
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
    pop af
    rombank
    ret

; hl = song header (its bank mapped, or a copy), a = the wanted difficulty
; (DIFF_*) -> the chart the song has for it: the wanted one, else the
; closest easier one, else the closest harder one (ChartOrder). Returns a =
; its difficulty, b = its level, de = the chart. Keeps hl.
SongChart::
    push hl
    ld b, a
    add a
    add b                       ; wanted * 3: its row of ChartOrder
    add LOW(ChartOrder)
    ld e, a
    adc HIGH(ChartOrder)
    sub e
    ld d, a                     ; de = the difficulties to try, in order
    ld c, NUM_DIFFS
.try
    ld a, [de]
    ld b, a                     ; b = difficulty
    pop hl
    push hl
    add a
    add b                       ; * CHARTENT_SIZE
    ASSERT CHARTENT_SIZE == 3 && CHARTENT_CHART == 1
    add SONGHDR_CHARTS + CHARTENT_CHART
    add l
    ld l, a
    adc h
    sub l
    ld h, a                     ; hl = the entry's chart pointer
    ld a, [hli]
    or [hl]
    jr nz, .found
    inc de
    dec c
    jr nz, .try                 ; (song_begin makes sure one exists)
.found
    ld d, [hl]
    dec hl
    ld e, [hl]                  ; de = chart
    dec hl
    ld c, b
    ld b, [hl]                  ; b = level
    ld a, c                     ; a = difficulty
    pop hl
    ret

; Per wanted difficulty: the order to look for a chart in.
ChartOrder:
    ASSERT DIFF_EASY == 0 && DIFF_NORMAL == 1 && DIFF_HARD == 2
    db DIFF_EASY, DIFF_NORMAL, DIFF_HARD
    db DIFF_NORMAL, DIFF_EASY, DIFF_HARD
    db DIFF_HARD, DIFF_NORMAL, DIFF_EASY

; a = SongList index: start it as a preview (music only, no playfield).
; The preview skips the song's lead-in: the music starts at once and the
; clock at SONGHDR_LEAD. Callable from banked code. Stop it with AudioStopSong.
PreviewSong::
    ld b, a
    ldh a, [hCurROMBank]
    push af
    ld a, b
    call SongHeader
    call AudioStartMusic
    pop af
    rombank
    ret

; a = bank, hl = routine: call it with that bank mapped, then map the
; previous bank again. See the farcall macro.
FarCall::
    ld b, a
    ldh a, [hCurROMBank]
    push af
    ld a, b
    rombank
    call .jumpHL
    pop af
    rombank
    ret
.jumpHL
    jp hl

; --- Helpers ----------------------------------------------------------------
; Switch the CPU to CGB double speed (no-op if already there).
EnableDoubleSpeed:
    ldh a, [rKEY1]
    bit 7, a
    ret nz
    ld a, 1
    ldh [rKEY1], a
    ld a, P1F_GET_NONE
    ldh [rP1], a
    xor a
    ldh [rIE], a
    stop
    ret

; Wait for VBlank (polling) and turn the LCD off. Call with interrupts off.
LCDOff::
    ldh a, [rLCDC]
    bit 7, a
    ret z
.wait
    ldh a, [rLY]
    cp SCRN_Y
    jr c, .wait
    xor a
    ldh [rLCDC], a
    ret

ClearVRAM:
    ld hl, _VRAM
    ld bc, _VRAM_END - _VRAM
.loop
    xor a
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ret

; Hide all sprites in the shadow OAM.
ClearShadowOAM::
    ld hl, wShadowOAM
    ld b, OAM_COUNT * 4
    xor a
.loop
    ld [hli], a
    dec b
    jr nz, .loop
    ret

CopyOAMDMARoutine:
    ld hl, OAMDMARoutine
    ld de, hOAMDMA
    ld b, OAMDMARoutine.end - OAMDMARoutine
.loop
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .loop
    ret

; Copied to HRAM; copies wShadowOAM to OAM (the CPU may only touch HRAM
; meanwhile). The transfer takes 160 M-cycles; 80 loops of 4 = 320, safe.
OAMDMARoutine:
    ld a, HIGH(wShadowOAM)
    ldh [rDMA], a
    ld a, 80
.wait
    dec a
    jr nz, .wait
    ret
.end

; --- Interrupts ---------------------------------------------------------------
; VBlank order: screen VRAM updates first (VBlank time is short), then OAM,
; then the scene's VRAM updates, then audio.
VBlankHandler:
    push af
    push bc
    push de
    push hl
    ldh a, [hCurROMBank]        ; give the interrupted code its bank back
    push af
    ldh a, [hGameState]
    cp STATE_PLAY
    jr nz, .notPlay
    call PlayfieldVBlank
    call hOAMDMA
    call SceneVBlank
    jr .audio
.notPlay
    cp STATE_RESULTS
    jr z, .results
    cp STATE_TITLE
    jr z, .title
    cp STATE_OPTIONS
    jr z, .options
    farcall MenuVBlank
    jr .oam
.results
    farcall ResultsVBlank
    jr .oam
.title
    farcall TitleVBlank
    jr .oam
.options
    farcall OptionsVBlank
.oam
    call hOAMDMA
.audio
    call AudioUpdate
    pop af
    rombank
    ld hl, hFrameCounter
    inc [hl]
    jr nz, .noCarry
    inc hl
    inc [hl]
.noCarry
    ld a, 1
    ldh [hVBlankDone], a
    pop hl
    pop de
    pop bc
    pop af
    reti

; Only the playfield uses STAT (its LYC split).
StatHandler:
    push af
    ldh a, [hGameState]
    cp STATE_PLAY
    jr nz, .other
    pop af
    jp PlayfieldStat
.other
    pop af
    reti

; --- RAM -------------------------------------------------------------------
SECTION "Shadow OAM", WRAM0, ALIGN[8]
wShadowOAM:: ds OAM_COUNT * 4   ; copied to OAM every VBlank; slots per module

SECTION "Core WRAM", WRAM0
wDebugStartSong:: db        ; test hook: song index + 1, 0 = nothing
wCurrentSong::    db        ; SongList index of the song being played
wDifficulty::     db        ; the chosen difficulty (DIFF_*; SaveInit loads it)
wPlayDiff::       db        ; the difficulty of the chart being played
wSongStarts::     db        ; +1 each time a song has started (tests wait on it)
wPending::        db        ; requested screen: state + 1, 0 = none
wPendingSong::    db        ; song for a requested STATE_PLAY
wDebugGoTo::      db        ; test hook: state + 1 -> go to that screen

SECTION "Stack", WRAM0
    ds $100
wStackTop:

SECTION "Core HRAM", HRAM
hFrameCounter:: dw   ; 16-bit, incremented every VBlank (not the song clock)
hCurROMBank::   db   ; ROMX bank currently mapped; see the rombank macro
hVBlankDone::   db   ; set by VBlank, cleared by the main loop
hGameState::    db   ; STATE_MENU / STATE_PLAY / STATE_RESULTS
hOAMDMA::       ds OAMDMARoutine.end - OAMDMARoutine
