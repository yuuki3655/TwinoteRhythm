; Playfield: note scrolling, input, judgment, keysounds and HUD.
; API and rules: docs/engine-contract.md. Layout: docs/game-design.md.
;
; How the screen is built
; -----------------------
; * Lanes (x 0-87, lines 0-126): BG map $9800, scrolled with SCY. The lane
;   area is a bitmap: map row r, column c (c = 0-10) always shows its own tile
;   (rows 0-22 -> VRAM bank 0 tiles 0-252, rows 23-31 -> bank 1 tiles 0-98),
;   and the playfield draws notes, holds and beat / bar lines into those tiles
;   pixel by pixel. So a note sits at its exact pixel (no tile snapping), and
;   notes, hold bodies and taps can overlap freely.
; * Chart space: a note at song frame f has its bottom pixel at
;   P(f) = f * SPEED / 256 ("chart pixels", 16-bit, wraps). Chart pixel p is
;   at map y (7 - p) & 255, and SCY = (7 - 126 - P(now)) & 255, so the note's
;   bottom row is on screen line 126 (right above the judgment line) exactly
;   at frame f.
; * A "band" is 8 chart pixels (p = 8b .. 8b+7) = one map row,
;   row (-b) & 31. New bands are drawn a little above the visible area; bands
;   are drawn again when a note in them is hit (it disappears).
; * Line 127-143 (judgment line, then the input icons right under it): at
;   LYC 126 the STAT handler waits for HBlank and switches the BG to map $9C00
;   with a fixed scroll (SCX 96, SCY 32), so the strip comes from map $9C00
;   rows 19-21, columns 12-22 and never scrolls.
; * Right panel: the window (WX 95, WY 0), map $9C00 rows 0-17, columns 0-8.
;   Row 1: the song's title and the level of its chart (LoadTitle: drawn once,
;   no cost during play). Rows 2-8 (the animation box) belong to the scene
;   module. Rows 13-16: the judgment counters (BuildCountRow, one row per frame).
; * The judgment word (window row 12) is halfway between the combo and the
;   counters, 4 px off the tile grid, without tiles or sprites of its own: the
;   STAT handler moves the window off-screen (WX) for lines 96-99 and 108-111.
;   Its line counter stops meanwhile, so row 12 shows on lines 100-107 and
;   rows 13-16 on lines 112-143 (row 17 never shows). The BG shows in the
;   gaps: columns 11-31 of map $9800 are blank panel tiles.
; * Held inputs light their lane (UpdateBeams, HudBuild):
;   - icons: the strip's icon tiles (rows 20-21) are swapped for held
;     versions (brighter icon, the held D-pad arms, a glow line under the
;     judgment line). Only when hJoyHeld changes: 22 map bytes in VBlank.
;   - key beams: 2 sprites (OAM slots 32-39, 8x8, OBJ palette 6, or 7 (yellow)
;     while the lane's last press was a Great: wBeamGreat) per lit lane on
;     lines 119-126, a 3-shade glow rising from the
;     judgment line. They have the BG-priority bit, so they only show over
;     lane background (BG color 0): notes, hold bodies, beat lines and
;     separators stay on top. Full while held, then 2 dimmer steps over
;     4 frames (BEAM_FADE). 8 slots = 4 lanes: with all 5 lanes lit, the A lane
;     gets no beam (its icon still lights). Hidden while paused. Built in
;     wShadowOAM in PlayfieldUpdate (no VBlank cost; the core's OAM DMA
;     copies it).
; * Shared with the scene: BG palette 4, OBJ palettes 0-5, OAM slots 0-31 and
;   VRAM bank 1 tiles 216-255 are the scene's; sprites stay on (8x8).
; * Pause menu: drawn into the lane bitmap (7 map rows over the lanes, palette
;   PAL_PANEL) while the other lane palettes are dimmed.
;
; D-pad notes and holds (shapes: gfx/make_gfx.py)
; -----------------------------------------------
; * RenderBand collects draw items for a band (codes: see BODY_CODE), draws
;   hold bodies, clears the body around every D-pad note (ClearGap: its 8
;   rows plus 1 above and below, cap width), then draws the heads on top.
;   A D-pad note 8 px away from a band adds an item there only for its gap.
;   ClearGap also clears D-pad tile 0 (lane x 0-1) when a left rail is there.
; * Taps are 16x8 silhouettes (ShapeDpad); a tap with two directions
;   is one diagonal arrow (codes 8-11). Left notes, left rails and the
;   up-left / down-left arrows reach the lane's left edge (lane x 0-1 is in
;   D-pad tile 0); the rest is in tiles 1-2.
; * Hold bodies (DrawBody) are 8 px wide in D-pad tiles 1-2 (the left rail:
;   tiles 0-1): an 8-line
;   pattern with a chevron, line l of a band showing row (~P - l) & 7, so the
;   chevrons stay put relative to the note; a 3-line T-bar cap tops it at
;   P(end) + 5. Body style from the note state (HoldStyle): normal, held
;   (bright), dimmed (missed / broken / done). When a hold's style changes,
;   ScheduleSweep draws its visible bands again, bottom up, with the band
;   uploads left free that frame (at most 2 bands per frame in all, as
;   before: the VBlank cost per frame does not grow).
; * Button long notes: the head is the lane note, the body (DrawBody, codes
;   from BTN_BODY_CODE) is 8 px wide in the lane's 2 tiles with the same
;   cap and styles, in the lane's fixed palette. A button note over a button
;   body clears the body around it (ClearBtnGap), like ClearGap.
;
; CPU time per frame (tests/test_play_perf.py)
; --------------------------------------------
; PlayfieldUpdate must have the next VBlank's uploads ready before that
; VBlank (else they wait a frame: an "overrun"), with SceneUpdate after it.
; So the per-frame work is kept small and the occasional big jobs are spread:
; * at most 2 bands are drawn per frame (new, redrawn after a hit, sweep);
;   DrawBody / DrawHead blit with the inline blit_pair / body_line macros;
; * RenderBand only examines the note slots whose band range (wSlotBands,
;   set when a note is loaded) holds the band;
; * ScheduleSweep looks at the hold styles only after a note changed state
;   (wStyleCheck), not every frame;
; * keysound scans for a rare combo (up to 255 events) run KS_SCAN_NOW events
;   at the judgment and the rest KS_SCAN_FRAME per frame (KsAfterJudge);
; * the key beam sprites are only rewritten when a glow level changes.
; A dense song (neon_drive) needs < 100 of the ~140 lines in its worst frame.

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "song.inc"
INCLUDE "src/play/gfx.inc"

IF !DEF(rHDMA1)
DEF rHDMA1 EQU $FF51
DEF rHDMA2 EQU $FF52
DEF rHDMA3 EQU $FF53
DEF rHDMA4 EQU $FF54
DEF rHDMA5 EQU $FF55
ENDC

; --- Tunables ----------------------------------------------------------------
; Scroll speed: wSpeed (8.8 px/frame) from the speed setting, see SpeedTable.
; Lead time (126 px): 168 frames at 0.75 px, 101 at 1.25 px (default), 63 at 2.
DEF WIN_GREAT    EQU 2          ; judgment windows, +- frames
DEF WIN_GOOD     EQU 5
DEF WIN_BAD      EQU 8
DEF HOLD_EARLY   EQU 10         ; a hold may be released this many frames early
DEF HOLD_DROPOUT EQU 4          ; ... or released this many frames in a row anywhere
    ASSERT HOLD_DROPOUT < HOLD_EARLY
DEF JUDGE_SHOW   EQU 30         ; frames the judgment word stays up
DEF LOOKAHEAD    EQU 16         ; draw bands this many pixels above the screen
DEF SCORE_GREAT  EQU $0100      ; BCD
DEF SCORE_GOOD   EQU $0050
DEF SCORE_BAD    EQU $0010
DEF SCORE_HOLD   EQU $0100      ; completed hold
DEF BEAT_DOTS    EQU $AA        ; beat lines are dotted (bar lines solid)
DEF BAR_LINE     EQU 8          ; wRowBeat: tile line 0-7, + this for a bar line
DEF KS_SCAN_MAX  EQU 255        ; events scanned for "next note with this combo"
DEF KS_SCAN_NOW  EQU 24         ; ... of them at the judgment, the rest queued:
DEF KS_SCAN_FRAME EQU 48        ; ... this many per frame (KsQueueStep)
DEF KSQ_MAX      EQU 8          ; queued scans
DEF KSQ_SIZE     EQU 5          ; event, events left, combo, keysound index
DEF AUTO_PAUSE   EQU 60         ; frames without a new press (from a miss) -> pause
DEF AUTO_PAUSE_MISSES EQU 2     ; ... once at least this many notes were missed
    ASSERT AUTO_PAUSE < 256
DEF COUNT_IN     EQU 40         ; frames between Continue and the music going on
DEF SPEED_DEFAULT EQU 5         ; settings (src/save): speed 1-9, offset +-20
DEF OFFSET_LIMIT EQU 20

ASSERT PAL_SCENE == 4 && PAL_UP == 5 && PAL_DOWN == 6 && PAL_LR == 7
ASSERT GFX_STATIC_FIRST + GFX_STATIC_COUNT <= T_TITLE1, "bank 1 tiles 210-215 are the title's"
ASSERT T_TITLE1 + TITLE_TILES1 <= 216, "bank 1 tiles 216-255 are the scene's"

; --- Layout --------------------------------------------------------------------
DEF JUDGE_LINE   EQU 126        ; last scrolling line; note bottoms land here
DEF SCY_BASE     EQU (7 - JUDGE_LINE) & $FF
DEF LANE_COLS    EQU 11
DEF BAND_BYTES   EQU LANE_COLS * 16
DEF BANK0_ROWS   EQU 23         ; map rows 0-22 use bank 0 tiles, 23-31 bank 1
ASSERT BANK0_ROWS * LANE_COLS <= T_TITLE0 && T_TITLE0 + TITLE_TILES0 <= 256
ASSERT (32 - BANK0_ROWS) * LANE_COLS <= GFX_STATIC_FIRST
DEF LYC_SPLIT    EQU JUDGE_LINE ; switch during this line's HBlank
; The window is hidden for two gaps of 4 lines, above and below the judgment word
; (see the header). Switched in the HBlank of the line before.
DEF WIN_GAP      EQU 4
DEF WIN_GAP1     EQU PANEL_JUDGE_ROW * 8
DEF WIN_GAP2     EQU WIN_GAP1 + WIN_GAP + 8
ASSERT PANEL_COUNT_ROW == PANEL_JUDGE_ROW + 1
ASSERT (PANEL_COUNT_ROW + 4) * 8 + 2 * WIN_GAP == SCRN_Y, "the counters end at the screen bottom"
ASSERT WIN_GAP2 + WIN_GAP < LYC_SPLIT
DEF LYC_FIRST    EQU WIN_GAP1 - 1   ; the frame's first STAT interrupt
DEF STRIP_ROW    EQU 19         ; map $9C00 row shown at the judgment line
                                ; (its last pixel row), then STRIP_ROWS - 1 icon rows
DEF STRIP_COL    EQU 12
DEF STRIP_SCX    EQU STRIP_COL * 8
DEF STRIP_SCY    EQU (STRIP_ROW + 1) * 8 - (JUDGE_LINE + 2)
ASSERT JUDGE_LINE + 2 + (STRIP_ROWS - 1) * 8 == SCRN_Y, "the strip ends at the screen bottom"
ASSERT STRIP_ROW + STRIP_ROWS <= 32
; Key beams (sprites, see the header)
DEF BEAM_Y       EQU JUDGE_LINE - 7 + 16    ; OAM Y: lines 119-126
DEF BEAM_FADE    EQU 6          ; glow while held; level = glow / 2, so a release
                                ; fades 2, 2, 1, 1 then off (4 frames)
DEF BEAM_LANES   EQU OAM_PLAY_COUNT / 2
DEF BEAM_ATTR    EQU %10000000 | ATTR_BANK1 ; behind BG colors 1-3, tile in bank 1
DEF MAP0         EQU $9800
DEF MAP1         EQU $9C00
; LCDC: on, window map $9C00, window on, tiles $8000, 8x8 sprites on, BG on;
; BG map $9800 (lanes) / $9C00 (strip)
DEF LCDC_TOP     EQU %11110011
DEF LCDC_BOTTOM  EQU %11111011
ASSERT (LCDC_TOP & LCDC_BOTTOM & (LCDCF_OBJON | %100)) == LCDCF_OBJON, "sprites on, 8x8"
DEF WIN_X        EQU 88 + 7
DEF WIN_X_OFF    EQU 200        ; never reached: no window on the line. (Not by
                                ; LCDC bit 5: a CGB then drops the window for the
                                ; rest of the frame)

; --- Judgments -------------------------------------------------------------------
DEF JUDGE_NONE   EQU 0
DEF JUDGE_GREAT  EQU 1
DEF JUDGE_GOOD   EQU 2
DEF JUDGE_BAD    EQU 3
DEF JUDGE_MISS   EQU 4

; --- Live notes: 64 slots of 16 bytes --------------------------------------------
DEF NOTE_SLOTS   EQU 64
DEF NOTE_SIZE    EQU 16
RSRESET
DEF NOTE_STATE   RB 1
DEF NOTE_TYPE    RB 1           ; CHART_NOTE or CHART_HOLD
DEF NOTE_COMBO   RB 1           ; PAD_* combo (D-pad hold: its direction)
DEF NOTE_SOUND   RB 1
DEF NOTE_FRAME   RW 1
DEF NOTE_PIX     RW 1           ; P(frame)
DEF NOTE_END     RW 1           ; hold end frame
DEF NOTE_ENDPIX  RW 1           ; P(end)
DEF NOTE_CHART   RW 1           ; address of the chart event
DEF NOTE_KSIDX   RB 1           ; keysound table index ($FF: none)
DEF NOTE_DRAW    RB 1           ; 0-3 button lane, 4-7 arrow up/down/left/right,
                                ; DRAW_TAP: arrows of NOTE_COMBO. A hold starting
                                ; while a perpendicular one is held: | diagonal << 4
                                ; (head drawn as diagonal 8-11, see MarkDiagonalHead)
ASSERT _RS == NOTE_SIZE
DEF NOTE_RELEASED EQU NOTE_SOUND    ; ST_HOLDING: frames released in a row
DEF DRAW_TAP     EQU $FE

DEF ST_FREE      EQU 0
DEF ST_PENDING   EQU 1          ; head drawn, can be hit
DEF ST_HOLDING   EQU 2          ; hold head hit, body drawn, being held
DEF ST_MISSED    EQU 3          ; drawn, no longer judged
DEF ST_HOLD_END  EQU 4          ; hold finished (completed or broken), body drawn

; --- Keysound table: 9 D-pad states x 4 buttons, then 8 D-pad taps --------------
;   index = state * 4 + button bit (A 0, B 1, SELECT 2, START 3)       0-35
;   index = 36 + state - 1 for a D-pad tap (state 1-8)                 36-43
;   states: 0 none, 1 U, 2 D, 3 L, 4 R, 5 UL, 6 UR, 7 DL, 8 DR
DEF KS_ENTRIES   EQU 44

DEF HUD_SCORE    EQU 1
DEF HUD_COMBO    EQU 2
DEF HUD_JUDGE    EQU 4
DEF HUD_ICONS    EQU 8
DEF HUD_ALL      EQU 15

DEF MAX_ITEMS    EQU 16         ; draw items per band
; Draw item codes: 0-3 button lane, 4-7 D-pad arrow (up, down, left, right),
; 8-11 diagonal arrow (up-left, up-right, down-left, down-right),
; BODY_CODE + (variant * HOLD_STYLES + style) * 4 + direction: hold body
; (style: see HoldStyle; variant 0 full width, 1 / 2 a narrow rail on the
; left / right where two long notes overlap, see SplitBodies),
; BTN_BODY_CODE + style * 4 + lane: button hold body
DEF BODY_CODE    EQU $10
DEF RAIL_CODES   EQU HOLD_STYLES * 4 ; code distance between the variants
DEF BTN_BODY_CODE EQU BODY_CODE + HOLD_VARIANTS * RAIL_CODES
DEF DIRTY_MAX    EQU 8
DEF VB_BAND_SIZE EQU 7 + LANE_COLS ; src, vbk, dst, map, attributes

; Pause states (wPauseState)
DEF PAUSE_NONE   EQU 0
DEF PAUSE_MENU   EQU 1          ; menu shown, waiting for a choice
DEF PAUSE_COUNT  EQU 2          ; Continue chosen: menu gone, count-in running
DEF MENU_CONTINUE EQU 0
DEF MENU_RETRY   EQU 1
DEF MENU_QUIT    EQU 2

; hl = anywhere inside a note slot -> hl = that slot's field \1
MACRO slot_field
    ld a, l
    and $F0
    or \1
    ld l, a
ENDM

; Advance hl to the next slot; jump to \1 while there are slots left
; (up to wSlotEnd, just past the highest slot in use).
MACRO next_slot
    ld a, l
    and $F0
    add NOTE_SIZE
    ld l, a
    jr nc, :+
    inc h
:
    ld a, [wSlotEnd]
    cp l
    jp nz, \1
    ld a, [wSlotEnd + 1]
    cp h
    jp nz, \1
ENDM

; hl = (inverted mask, p0, p1), de = byte 0 of a tile line inside a 16-byte
; aligned tile: merge the pixels in. -> hl + 3, de + 1. Uses b.
MACRO blit_pair
    ld b, [hl]
    inc hl
    ld a, [de]
    and b
    or [hl]
    ld [de], a
    inc hl
    inc e
    ld a, [de]
    and b
    or [hl]
    ld [de], a
    inc hl
ENDM

; One hold body line: hl = pattern row (tile 1 then tile 2: mask, p0, p1
; each), de = the line in tile 1. -> hl + 6, de = the next line. Keeps bc.
MACRO body_line
    push bc
    blit_pair
    ld a, e                     ; tile 2, same line
    add 15
    ld e, a
    jr nc, :+
    inc d
:
    blit_pair
    ld a, e                     ; tile 1, next line
    sub 15
    ld e, a
    jr nc, :+
    dec d
:
    pop bc
ENDM

; de = de - [\1] (16-bit)
MACRO sub_de_mem
    ld a, [\1]
    ld c, a
    ld a, e
    sub c
    ld e, a
    ld a, [\1 + 1]
    ld c, a
    ld a, d
    sbc c
    ld d, a
ENDM

; hl = [\1]
MACRO ld_hl_mem
    ld a, [\1]
    ld l, a
    ld a, [\1 + 1]
    ld h, a
ENDM

; [\1] = hl
MACRO st_hl_mem
    ld a, l
    ld [\1], a
    ld a, h
    ld [\1 + 1], a
ENDM

; Init-only code (and song start code that doesn't read the song bank): in
; the bank of its graphics (ROM0 is full). farcall it.
SECTION FRAGMENT "Playfield init", ROMX

; =============================================================================
; PlayfieldInit: LCD is off. Load graphics, maps, palettes; LCD on.
; Called with farcall: it is in the bank of GfxStaticTiles.
; =============================================================================
PlayfieldInit::
    ASSERT BANK(PlayfieldInit) == BANK(GfxStaticTiles)
    ld hl, GfxPalettes
    call LoadPalettes
    ld a, BCPSF_AUTOINC | OBJPAL_BEAM * 8   ; OBJ palettes 6-7 (key beams)
    ldh [rOCPS], a
    ld hl, GfxObjPalettes
    ld b, 2 * 8
.objPal
    ld a, [hli]
    ldh [rOCPD], a
    dec b
    jr nz, .objPal
    ASSERT OBJPAL_BEAM_GREAT == OBJPAL_BEAM + 1

    ; static tiles -> VRAM bank 1 (from the init graphics bank)
    ldh a, [hCurROMBank]
    push af
    ld a, BANK(GfxStaticTiles)
    rombank
    ld a, 1
    ldh [rVBK], a
    ld hl, GfxStaticTiles
    ld de, $8000 + GFX_STATIC_FIRST * 16
    ld bc, GfxStaticTilesEnd - GfxStaticTiles
    call MemCopy
    ld hl, GfxHoldTables        ; hold bodies -> WRAM (read during play)
    ld de, wHoldPattern
    ld bc, GfxHoldTablesEnd - GfxHoldTables
    call MemCopy
    ASSERT BANK(GfxHoldTables) == BANK(GfxStaticTiles)
    ASSERT GfxHoldTablesEnd - GfxHoldTables == HOLD_PATTERN_BYTES + HOLD_CAP_BYTES + HOLD_BTN_PATTERN_BYTES + HOLD_BTN_CAP_BYTES
    pop af
    rombank

    ; lane map $9800: fixed tile per cell, attributes (bank 1)
    ld hl, MAP0
    ld b, 0                     ; row
.laneAttrRow
    ld c, 0
.laneAttrCol
    push hl
    ld a, c
    ld hl, LaneColPal
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl]
    pop hl
    ld e, a
    ld a, b
    cp BANK0_ROWS
    ld a, e
    jr c, .attrBank0
    or ATTR_BANK1
.attrBank0
    ld [hli], a
    inc c
    ld a, c
    cp 32
    jr nz, .laneAttrCol
    inc b
    ld a, b
    cp 32
    jr nz, .laneAttrRow

    xor a
    ldh [rVBK], a
    ld hl, MAP0
    ld b, 0                     ; row
    ld e, 0                     ; tile number
.laneMapRow
    ld a, b
    cp BANK0_ROWS
    jr nz, .noRestart
    ld e, 0                     ; bank 1 tiles start again at 0
.noRestart
    ld c, LANE_COLS
.laneMapCol
    ld a, e
    ld [hli], a
    inc e
    dec c
    jr nz, .laneMapCol
    ld c, 32 - LANE_COLS        ; the rest is blank
    ld a, T_BLANK0
.laneMapBlank
    ld [hli], a
    dec c
    jr nz, .laneMapBlank
    inc b
    ld a, b
    cp 32
    jr nz, .laneMapRow

    ; window panel and strip ($9C00)
    call LoadPanelMaps

    ; clear the notes and draw every lane row empty
    call ClearNoteState
    xor a
    ld [wSongActive], a
    ld [wBeatOn], a
    ld b, 32
    ld hl, 0
.emptyRows
    push bc
    push hl
    xor a
    ld [wVBBandCount], a
    call RenderBandToSlot
    call UploadBands
    pop hl
    ld de, -8
    add hl, de
    pop bc
    dec b
    jr nz, .emptyRows

    ld hl, wBeamGlow
    ld b, 5 * 2                 ; and wBeamPal
    xor a
    call MemFill
    ld [wBeamGreat], a
    ldh [hJoyHeld], a
    ldh [hJoyPressed], a
    ld [wVBReady], a
    ld [wPauseState], a
    ld [wPalRequest], a
    ld [wMenuDirty], a
    ld [wPlayDebugPause], a
    ld [wScore], a
    ld [wScore + 1], a
    ld [wScore + 2], a
    ld [wScore + 3], a
    ld [wCombo], a
    ld [wCombo + 1], a
    ld [wComboBCD], a
    ld [wComboBCD + 1], a
    ld [wLastJudgment], a
    ld [wJudgeTimer], a
    ld hl, wJudgeCounts
    ld b, 4 * 2
    call MemFill
    call AllCountRows
    ld a, HUD_ALL
    ld [wHudChanged], a
    call HudBuild
    call HudFlush

    ; registers
    ld a, SCY_BASE
    ldh [hScy], a
    ldh [rSCY], a
    xor a
    ldh [rSCX], a
    ld a, WIN_X
    ldh [rWX], a
    xor a
    ldh [rWY], a
    ld a, LYC_FIRST
    ldh [rLYC], a
    ld a, STATF_LYC
    ldh [rSTAT], a
    ld a, LCDC_TOP
    ldh [rLCDC], a
    ret

; Copy the panel (window) and strip maps + attributes into $9C00, then draw
; the title row (LoadTitle).
; Rows 2-8 (the animation box) belong to the scene module and are skipped.
; In the bank of GfxPanelMap: farcall it from ROM0.
DEF BOX_ROW_FIRST EQU 2
DEF BOX_ROWS      EQU 7
LoadPanelMaps:
    ASSERT BANK(LoadPanelMaps) == BANK(GfxPanelMap)
    ld hl, GfxPanelMap
    ld de, MAP1
    ld b, BOX_ROW_FIRST
    ld c, 9
    xor a
    call CopyRect
    ld hl, GfxPanelMap + (BOX_ROW_FIRST + BOX_ROWS) * 9
    ld de, MAP1 + (BOX_ROW_FIRST + BOX_ROWS) * 32
    ld b, 18 - BOX_ROW_FIRST - BOX_ROWS
    ld c, 9
    xor a
    call CopyRect
    ld hl, GfxPanelAttr
    ld de, MAP1
    ld b, BOX_ROW_FIRST
    ld c, 9
    ld a, 1
    call CopyRect
    ld hl, GfxPanelAttr + (BOX_ROW_FIRST + BOX_ROWS) * 9
    ld de, MAP1 + (BOX_ROW_FIRST + BOX_ROWS) * 32
    ld b, 18 - BOX_ROW_FIRST - BOX_ROWS
    ld c, 9
    ld a, 1
    call CopyRect
    ld hl, GfxStripMap
    ld de, MAP1 + STRIP_ROW * 32 + STRIP_COL
    ld b, STRIP_ROWS
    ld c, LANE_COLS
    xor a
    call CopyRect
    ld hl, GfxStripAttr
    ld de, MAP1 + STRIP_ROW * 32 + STRIP_COL
    ld b, STRIP_ROWS
    ld c, LANE_COLS
    ld a, 1
    call CopyRect
    ; fall through (the maps reset the badge's palette)

; Panel row 1: the title of wCurrentSong and the level badge of its chart
; wPlayDiff. The map (LoadPanelMaps) shows tiles of their own, drawn here: 8
; for the title (16 characters of 4 px, color 2), 1 for the badge, whose
; palette is the difficulty's. LCD off; in the bank of the font; wStage is
; free then.
DEF TITLE_CHARS EQU SONGHDR_BPM - SONGHDR_TITLE
DEF TITLE_STAGE EQU 64          ; offset in wStage: the header copy, then the tiles
    ASSERT SONGHDR_SIZEOF <= TITLE_STAGE
    ASSERT TITLE_CHARS / 2 + 1 == TITLE_TILES0 + TITLE_TILES1
    ASSERT TITLE_STAGE + (TITLE_CHARS / 2 + 1) * 16 <= BAND_BYTES * 2
LoadTitle:
    ASSERT BANK(LoadTitle) == BANK(GfxTitleFont) && BANK(LoadTitle) == BANK(GfxTitleBadges)
    ld a, [wCurrentSong]
    ld de, wStage
    call SongReadHeader
    ld hl, wStage + SONGHDR_TITLE
    ld de, wStage + TITLE_STAGE
    ld b, TITLE_CHARS / 2
.cell                           ; two characters -> a tile
    push bc
    ld a, [hli]
    ld c, a
    ld a, [hli]
    push hl
    call TitleGlyph
    push hl
    ld a, c
    call TitleGlyph             ; hl = the left glyph
    pop bc                      ; bc = the right one
    xor a
    ld [de], a
    inc de
    ld [de], a
    inc de
    REPT 6
        xor a                   ; plane 0
        ld [de], a
        inc de
        ld a, [bc]
        inc bc
        ld [de], a
        ld a, [hli]
        swap a
        push hl
        ld h, d
        ld l, e
        or [hl]
        ld [hl], a              ; plane 1
        pop hl
        inc de
    ENDR
    xor a
    ld [de], a
    inc de
    ld [de], a
    inc de
    pop hl
    pop bc
    dec b
    jr nz, .cell

    ; the badge: the level, or the difficulty's letter without one
    push de
    ld hl, wStage
    ld a, [wPlayDiff]
    call SongChart              ; a = difficulty, b = level
    pop de
    ld c, a
    ld a, b
    and a
    jr nz, .level
    ld a, c
    add MAX_LEVEL + 1
.level
    dec a
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, l
    add LOW(GfxTitleBadges)
    ld l, a
    ld a, h
    adc HIGH(GfxTitleBadges)
    ld h, a
    ld b, 8
.badgeRow
    xor a
    ld [de], a
    inc de
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .badgeRow

    ld b, 0                     ; its palette
    ld hl, TitleBadgeAttrs
    add hl, bc
    ld a, 1
    ldh [rVBK], a
    ld a, [hl]
    ld [MAP1 + PANEL_TITLE_ROW * 32 + TITLE_CHARS / 2], a
    ld hl, wStage + TITLE_STAGE + TITLE_TILES0 * 16
    ld de, $8000 + T_TITLE1 * 16
    ld bc, TITLE_TILES1 * 16
    call MemCopy
    xor a
    ldh [rVBK], a
    ld hl, wStage + TITLE_STAGE
    ld de, $8000 + T_TITLE0 * 16
    ld bc, TITLE_TILES0 * 16
    jp MemCopy

; The badge's attributes per difficulty: green, amber, pink (like song select).
TitleBadgeAttrs:
    ASSERT DIFF_EASY == 0 && DIFF_NORMAL == 1 && DIFF_HARD == 2
    db PAL_LR | ATTR_BANK1, PAL_UP | ATTR_BANK1, PAL_A | ATTR_BANK1

; a = character -> hl = its glyph (a blank one if the font has none, like the
; title's 0 padding). Keeps bc, de.
TitleGlyph:
    sub ' '
    cp 64
    jr c, .inFont
    xor a
.inFont
    push de
    ld l, a
    ld h, 0
    ld d, h
    ld e, l
    add hl, hl
    add hl, de
    add hl, hl                  ; * 6
    ld de, GfxTitleFont
    add hl, de
    pop de
    ret

; Copy a b-rows x c-columns block from hl to the map at de, VRAM bank a.
; Only while the LCD is off.
CopyRect:
    ldh [rVBK], a
.row
    push bc
    push de
.col
    ld a, [hli]
    ld [de], a
    inc de
    dec c
    jr nz, .col
    pop de
    ld a, e
    add 32
    ld e, a
    adc d
    sub e
    ld d, a
    pop bc
    dec b
    jr nz, .row
    ret

; Settings (src/save): wSettingSpeed 1-9 -> wSpeed and wBeatNum (SpeedTable);
; wSettingOffset -20..20 -> wOffset (sign-extended). Out of range: defaults.
ReadSettings:
    ld a, [wSettingOffset]
    add OFFSET_LIMIT
    cp OFFSET_LIMIT * 2 + 1
    ld a, [wSettingOffset]
    jr c, .offsetOk
    xor a
.offsetOk
    ld [wOffset], a
    add a
    sbc a
    ld [wOffset + 1], a
    ld a, [wSettingSpeed]
    dec a
    cp SPEED_SETTINGS
    jr c, .speedOk
    ld a, SPEED_DEFAULT - 1
.speedOk
    push hl
    ld l, a
    ld h, 0
    add hl, hl
    ld d, h
    ld e, l
    add hl, hl
    add hl, de                  ; * 6
    ld de, SpeedTable
    add hl, de
    ld de, wSpeed
    ld bc, 6
    call MemCopy                ; wSpeed, then wBeatNum
    pop hl
    ret

; Scroll speed per setting: 8.8 px/frame, then the beat-line numerator
; 60 * 59.7275 * 256 * speed (see SetTempo).
MACRO speed_entry
    ASSERT (\1) >= $0080 && (\1) <= $0200, "speed must be 0.5-2 px/frame"
    dw \1
    dl 917414 * (\1)
ENDM
SpeedTable:
    speed_entry $00C0           ; 1: 0.75 px
    speed_entry $00E0           ; 2: 0.875
    speed_entry $0100           ; 3: 1
    speed_entry $0120           ; 4: 1.125
    speed_entry $0140           ; 5: 1.25 (default)
    speed_entry $0170           ; 6: 1.4375
    speed_entry $01A0           ; 7: 1.625
    speed_entry $01D0           ; 8: 1.8125
    speed_entry $0200           ; 9: 2
DEF SPEED_SETTINGS EQU (@ - SpeedTable) / 6
ASSERT SPEED_SETTINGS == 9

; wEighthStep = wTempo * wSpeed if the song has an exact tempo, else
; wBeatNum / wBpm / 2 (see SetTempo).
CalcEighthStep:
    ld hl, wTempo
    ld a, [hli]
    or [hl]
    inc hl
    or [hl]
    inc hl
    or [hl]
    jr z, .byBpm
    xor a
    ld hl, wEighthStep
    ld b, 4
    call MemFill
    ld a, [wSpeed]              ; 1/256 px: add and shift, low bit first
    ld c, a
    ld b, 8
.bit
    srl c
    call c, AddTempo            ; (no call: no carry)
    ld hl, wEighthStep + 3
    ld d, 4
.shift
    ld a, [hl]
    rra
    ld [hld], a
    dec d
    jr nz, .shift
    dec b
    jr nz, .bit
    ld a, [wSpeed + 1]          ; whole px
    and a
    ret z
    ld b, a
.whole
    call AddTempo
    dec b
    jr nz, .whole
    ret
.byBpm
    ld hl, wBeatNum
    ld de, wDivN
    ld bc, 4
    call MemCopy
    ld_hl_mem wBpm
    ld b, h
    ld c, l
    call Div32
    ld hl, wDivN + 3            ; / 2
    ld de, wEighthStep + 3
    ld b, 4
    and a
.halve
    ld a, [hld]
    rra
    ld [de], a
    dec de
    dec b
    jr nz, .halve
    ret

; wEighthStep += wTempo -> carry. Keeps bc.
AddTempo:
    ld hl, wTempo
    ld de, wEighthStep
    and a
    REPT 4
    ld a, [de]
    adc [hl]
    ld [de], a
    inc hl
    inc de
    ENDR
    ret

; [wDivN] (32-bit) /= bc. bc < $8000.
Div32:
    ld hl, 0
    ld a, 32
.loop
    push af
    ld a, [wDivN]
    add a
    ld [wDivN], a
    ld a, [wDivN + 1]
    adc a
    ld [wDivN + 1], a
    ld a, [wDivN + 2]
    adc a
    ld [wDivN + 2], a
    ld a, [wDivN + 3]
    adc a
    ld [wDivN + 3], a
    rl l
    rl h
    ld a, l
    sub c
    ld e, a
    ld a, h
    sbc b
    jr c, .noSub
    ld h, a
    ld l, e
    ld a, [wDivN]
    inc a
    ld [wDivN], a
.noSub
    pop af
    dec a
    jr nz, .loop
    ret

SECTION "Playfield", ROM0

; Palette of each lane map column (columns 11+ are under the window).
; Also read while drawing bands (the song's bank mapped): stays in ROM0.
LaneColPal:
    db PAL_DPAD_IDLE, PAL_DPAD_IDLE, PAL_DPAD_IDLE
    db PAL_SEL, PAL_SEL, PAL_SEL, PAL_SEL, PAL_B, PAL_B, PAL_A, PAL_A
    ds 32 - LANE_COLS, PAL_PANEL | ATTR_BANK1   ; blank: seen in the window gaps

; BG palettes 0-3 and 5-7 from hl (8 x 4 colors); palette 4 is the scene's.
LoadPalettes:
    ld a, BCPSF_AUTOINC
    ldh [rBCPS], a
    ld b, 4 * 8
.low
    ld a, [hli]
    ldh [rBCPD], a
    dec b
    jr nz, .low
    ld a, BCPSF_AUTOINC | 5 * 8
    ldh [rBCPS], a
    ld de, 8
    add hl, de
    ld b, 3 * 8
.high
    ld a, [hli]
    ldh [rBCPD], a
    dec b
    jr nz, .high
    ret

; Copy bc bytes from hl to de.
MemCopy:
    ld a, [hli]
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, MemCopy
    ret

; Fill b bytes at hl with a.
MemFill:
    ld [hli], a
    dec b
    jr nz, MemFill
    ret

ClearNoteState:
    ld hl, wNotes
    ld bc, NOTE_SLOTS * NOTE_SIZE
.clear
    xor a
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, .clear
    ld hl, wNotes + NOTE_SIZE
    st_hl_mem wSlotEnd
    ld hl, wSlotBands
    ld b, NOTE_SLOTS * 2
    xor a
    call MemFill
    xor a
    ld [wDirtyCount], a
    ld [wSweepOn], a
    ld hl, wRowBeat
    ld b, 32
    ld a, $FF
    jp MemFill

; =============================================================================
; PlayfieldStartSong: hl = song header (song bank mapped); plays the chart of
; wPlayDiff. Can be called again to restart. Turns the LCD off while it redraws everything.
; =============================================================================
PlayfieldStartSong::
    push hl
    di
    ldh a, [rLCDC]
    add a
    jr nc, .lcdOff              ; already off: LY stays 0
.waitVBlank
    ldh a, [rLY]
    cp SCRN_Y
    jr c, .waitVBlank
    xor a
    ldh [rLCDC], a
.lcdOff
    farcall ReadSettings
    pop hl

    ; chart, length and tempo. The song ends when both the music and the
    ; judged time have reached its length: length + max(offset, 0).
    push hl
    ld de, SONGHDR_LENGTH
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld a, [wOffset + 1]
    and a
    jr nz, .lengthSet           ; offset < 0
    ld a, [wOffset]
    add l
    ld l, a
    adc h
    sub l
    ld h, a
.lengthSet
    st_hl_mem wSongLength
    pop hl
    push hl
    ld a, [wPlayDiff]
    call SongChart              ; de = the chart of the chosen difficulty
    ld h, d
    ld l, e
    st_hl_mem wLoadPtr
    st_hl_mem wKsPtr
    pop hl
    ld de, SONGHDR_BPM
    add hl, de
    ld a, [hli]
    ld c, a
    ld a, [hli]
    ld b, a
    inc hl
    inc hl
    ASSERT SONGHDR_METERS == SONGHDR_BPM + 4
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    push hl
    or e
    ld h, d
    ld l, e
    jr nz, .meters
    ld hl, DefaultMeter
.meters
    ld a, [hli]                 ; the pickup
    ld [wMeterPickup], a
    push bc
    ld de, wTempo
    ld bc, 4
    call MemCopy
    pop bc
    ASSERT METERMAP_TEMPO == 1 && METERMAP_SIZEOF == METERMAP_TEMPO + 4 + 3
    inc hl                      ; (the scene's step)
    inc hl
    inc hl
    call StartMeter
    pop hl
    ld de, SONGHDR_LEAD - (SONGHDR_METERS + 2)
    add hl, de
    ld a, [hl]                  ; the music (beat 0) starts after the lead-in
    call SetTempo

    ; reset state
    call ClearNoteState
    xor a
    ld [wLoadPending], a
    ld [wLoadDone], a
    ld [wKsDone], a
    ld [wVBReady], a
    ld [wVBBandCount], a
    ld [wLastJudgment], a
    ld [wLastHitOffset], a
    ld [wJudgeTimer], a
    ld [wSoundRequests], a
    ld [wHoldsCompleted], a
    ld [wHoldsCompleted + 1], a
    ld [wPauseState], a
    ld [wMenuDirty], a
    ld [wPlayDebugPause], a
    ld [wIdleMiss], a
    ld [wIdle], a
    ld [wPauses], a
    ld [wHoldKeys], a
    ld [wKsQCount], a
    ld [wBeamGreat], a
    ld hl, wScore
    ld b, 4
    call MemFill
    ld hl, wCombo
    ld b, 2
    call MemFill
    ld hl, wMaxCombo
    ld b, 2
    call MemFill
    ld hl, wComboBCD
    ld b, 2
    call MemFill
    ld hl, wJudgeCounts
    ld b, 8
    call MemFill
    ld a, SOUND_NONE
    ld [wLastSoundRequest], a
    call KsDefaults
    ; "now" before the first frame: wSongFrame = $FFFF (-1), minus the offset
    ld a, [wOffset]
    cpl
    ld l, a
    ld a, [wOffset + 1]
    cpl
    ld h, a                     ; -1 - offset
    st_hl_mem wNow
    call PixelOf
    st_hl_mem wNowP
    ld_hl_mem wNow
    inc hl
    call PixelOf
    st_hl_mem wNextP            ; P(first frame shown)
    ld a, l                     ; bands from the one below it
    and $F8
    ld l, a
    ld de, -8
    add hl, de
    st_hl_mem wNextBandP
    ld a, 1
    ld [wSongActive], a

    ; draw the first screen (and the bands above it)
.firstBands
    xor a
    ld [wVBBandCount], a
    call ScheduleNewBands
    ld a, [wVBBandCount]
    and a
    jr z, .bandsDone
    call UploadBands
    jr .firstBands
.bandsDone
    farcall LoadPanelMaps
    call AllCountRows
    ld a, HUD_ALL
    ld [wHudChanged], a
    call HudBuild
    call HudFlush

    ld a, [wNextP]
    ld b, a
    ld a, SCY_BASE
    sub b
    ldh [hScy], a
    ldh [rSCY], a
    xor a
    ldh [rSCX], a
    ld a, LYC_FIRST
    ldh [rLYC], a
    ld a, WIN_X
    ldh [rWX], a
    ld a, LCDC_TOP
    ldh [rLCDC], a
    xor a
    ldh [rIF], a
    ei
    ret

; Keysound table at song start: every entry is the sound of the first note
; with its combo; entries without a note: SOUND_NONE for button combos,
; SOUND_SILENT for D-pad taps. Clears wKsAwait. Reads the whole chart.
KsDefaults:
    ld hl, wKeysounds
    ld b, KS_ENTRIES - 8
    ld a, SOUND_NONE
    call MemFill
    ld b, 8
    ld a, SOUND_SILENT
    call MemFill
    ld hl, wKsAwait             ; used as "entry set" flags meanwhile
    ld b, KS_ENTRIES
    xor a
    call MemFill
    ld_hl_mem wLoadPtr
.event
    inc hl
    inc hl
    ld a, [hld]
    dec hl
    cp CHART_END
    jr z, .done
    cp CHART_KEYSOUND
    jr z, .next
    push hl
    inc hl
    inc hl
    inc hl
    ld a, [hl]                  ; combo / direction
    call KsIndex
    pop hl
    cp $FF
    jr z, .next
    ld e, a
    ld d, 0
    push hl
    ld hl, wKsAwait
    add hl, de
    ld a, [hl]
    and a
    jr nz, .setAlready
    inc [hl]
    pop hl
    push hl
    call EventSound
    ld hl, wKeysounds
    add hl, de
    ld [hl], a
.setAlready
    pop hl
.next
    call NextEvent
    jr .event
.done
    ld hl, wKsAwait
    ld b, KS_ENTRIES
    xor a
    jp MemFill

; The meter of songs without a meter map: 4/4, a line every quarter.
DefaultMeter:
    meter_map 0
    meter 0, 2, 2, 2, 2

; hl = meter (song.inc) -> its bars left and bar pattern set, hl = the pattern.
StartMeter:
    ld a, [hli]
    ld [wMeterBars], a
    st_hl_mem wMeterBar
    ret

; bc = BPM, a = lead-in frames (beat 0 is at that frame); the first meter is
; started. Lines are a number of 8ths (30/BPM s) apart:
; step = 3583.65 * SPEED / BPM / 2 pixels (16.16) = wBeatNum / BPM / 2,
; wBeatNum = 60 * 59.7275 * 256 * SPEED (8.8); a song with an exact tempo
; (meter_map) has step = wTempo * SPEED instead.
SetTempo:
    ld e, a
    xor a
    ld [wBeatOn], a
    ld a, b
    or c
    ret z
    ld a, c
    ld [wBpm], a
    ld a, b
    ld [wBpm + 1], a
    push de
    farcall CalcEighthStep
    pop hl                      ; beat 0 sits on the middle row of a note at
    ld h, 0                     ; the lead's frame
    call PixelOf
    ld de, 4
    add hl, de
    xor a
    ld [wBeatPos], a
    ld [wBeatPos + 1], a
    ld a, l
    ld [wBeatPos + 2], a
    ld a, h
    ld [wBeatPos + 3], a
    ld a, [wMeterPickup]        ; the first bar line
    and a
    call nz, LineForward
.countIn                        ; lead-in lines: back by whole bars of the
    ld a, [wMeterBars]          ; first meter, to before frame 0
    and a
    jr z, .noEnd
    inc a
    ld [wMeterBars], a
.noEnd
    ld_hl_mem wMeterBar
.back
    ld a, [hli]
    and a
    jr z, .barDone
    push hl
    ld b, a
.eighth
    ld de, wBeatPos
    ld hl, wEighthStep
    ld c, 4
    and a
.sub
    ld a, [de]
    sbc [hl]
    ld [de], a
    inc hl
    inc de
    dec c
    jr nz, .sub
    dec b
    jr nz, .eighth
    pop hl
    jr .back
.barDone
    ld a, [wBeatPos + 3]
    add a
    jr nc, .countIn
    ld_hl_mem wMeterBar
    st_hl_mem wMeterPtr
    ld a, BAR_LINE
    ld [wBeatBar], a
    ld a, 1
    ld [wBeatOn], a
    ret

; =============================================================================
; PlayfieldVBlank: scroll registers, then the uploads PlayfieldUpdate prepared.
; Worst case: 2 bands by general DMA (2 x 176 bytes, ~180 us) + 22 attribute
; bytes + HUD map writes (<= 66 bytes, 22 of them the input icons, 3 a
; judgment counter row), or 56
; palette bytes (pause only). The key beams cost nothing here (shadow OAM).
; =============================================================================
PlayfieldVBlank::
    ldh a, [hScy]
    ldh [rSCY], a
    xor a
    ldh [rSCX], a
    ld a, LYC_FIRST
    ldh [rLYC], a
    ld a, WIN_X                 ; (in case the LCD went off in a gap)
    ldh [rWX], a
    ld a, LCDC_TOP
    ldh [rLCDC], a
    ld a, [wPalRequest]         ; pause menu: dim / restore the lanes
    and a
    jr z, .noPal
    dec a
    ld hl, GfxPalettesDim
    jr z, .pal
    ld hl, GfxPalettes
.pal
    call LoadPalettes
    xor a
    ld [wPalRequest], a
.noPal
    ld a, [wVBReady]
    and a
    ret z
    call UploadBands
    call HudFlush
    xor a
    ld [wVBReady], a
    ret

; Copy the bands listed in wVBBands into VRAM (general DMA) + attributes.
UploadBands:
    ld a, [wVBBandCount]
    and a
    ret z
    ld c, a
    ld hl, wVBBands
.band
    ld a, [hli]
    ldh [rHDMA1], a
    ld a, [hli]
    ldh [rHDMA2], a
    ld a, [hli]
    ldh [rVBK], a
    ld a, [hli]
    ldh [rHDMA3], a
    ld a, [hli]
    ldh [rHDMA4], a
    ld a, BAND_BYTES / 16 - 1   ; bit 7 clear: general DMA, done right away
    ldh [rHDMA5], a
    ld a, 1
    ldh [rVBK], a
    ld a, [hli]
    ld d, a
    ld a, [hli]
    ld e, a
    REPT LANE_COLS - 1
        ld a, [hli]
        ld [de], a
        inc e
    ENDR
    ld a, [hli]
    ld [de], a
    dec c
    jp nz, .band
    xor a
    ldh [rVBK], a
    ld [wVBBandCount], a
    ret

; =============================================================================
; PlayfieldStat: wait for the HBlank of line LYC, then
; * line before a window gap / last line of one: window hidden / shown,
;   and LYC = the next line to act on (PlayfieldVBlank sets the first one);
; * JUDGE_LINE: show the strip.
; =============================================================================
PlayfieldStat::
    push af
    ldh a, [rLYC]
    cp LYC_SPLIT
    jr z, .wait
    push bc                     ; b = WX, c = the next LYC
    ld bc, WIN_X_OFF << 8 | (WIN_GAP1 + WIN_GAP - 1)
    cp WIN_GAP1 - 1
    jr z, .gap
    ld bc, WIN_X << 8 | (WIN_GAP2 - 1)
    cp WIN_GAP1 + WIN_GAP - 1
    jr z, .gap
    ld bc, WIN_X_OFF << 8 | (WIN_GAP2 + WIN_GAP - 1)
    cp WIN_GAP2 - 1
    jr z, .gap
    ld bc, WIN_X << 8 | LYC_SPLIT
.gap
    ldh a, [rSTAT]
    and %11
    jr nz, .gap
    ld a, b
    ldh [rWX], a
    ld a, c
    ldh [rLYC], a
    pop bc
    pop af
    reti
.wait
    ldh a, [rSTAT]
    and %11
    jr nz, .wait
    ld a, LCDC_BOTTOM
    ldh [rLCDC], a
    ld a, STRIP_SCY
    ldh [rSCY], a
    ld a, STRIP_SCX
    ldh [rSCX], a
    pop af
    reti

; =============================================================================
; PlayfieldUpdate: once per frame from the main loop.
; =============================================================================
PlayfieldUpdate::
    call ReadJoypad
    ld a, [wSongActive]
    and a
    ret z
    ld a, [wPauseState]
    and a
    jp nz, PauseUpdate
    ld a, [wPlayDebugPause]     ; test hook: open the pause menu now
    and a
    jr z, .noDebugPause
    call OpenPause
    jr UpdateTail
.noDebugPause

    ; now = wSongFrame - offset: notes are judged and drawn against it
    ld a, [wOffset]
    ld e, a
    ld a, [wOffset + 1]
    ld d, a
    ld a, [wSongFrame]
    ld l, a
    sub e
    ld [wNow], a
    ld a, [wSongFrame + 1]
    ld h, a
    sbc d
    ld [wNow + 1], a
    ld a, h
    and l
    inc a
    jr z, UpdateTail            ; $FFFF: AudioUpdate has not run yet

    ; the song is over at its length (+ a positive offset): results
    ld a, [wSongLength]
    ld e, a
    ld a, l
    sub e
    ld a, [wSongLength + 1]
    ld e, a
    ld a, h
    sbc e
    jp nc, GoToResults

    ld_hl_mem wNow
    call PixelOf
    st_hl_mem wNowP

    call ProcessKeysoundEvents
    call TrackHolds
    call ProcessPresses
    call ProcessMisses
    call FreeNotes
    call KsQueueStep
    ld hl, wJudgeTimer
    ld a, [hl]
    and a
    jr z, .judgeShown
    dec [hl]
    jr nz, .judgeShown
    ld hl, wHudChanged
    set 2, [hl]                 ; HUD_JUDGE: hide the word
.judgeShown
    call TrackIdle
    ; fall through
; Scrolling, band and HUD updates for the next VBlank (also while paused).
UpdateTail:
    ; scroll for the next frame (the one shown while wSongFrame = now + 1)
    ld_hl_mem wNow
    inc hl
    call PixelOf
    st_hl_mem wNextP
    ld a, SCY_BASE
    sub l
    ldh [hScy], a
    call UpdateBeams

    ld a, [wVBReady]            ; last frame's uploads not done yet (overrun)
    and a
    ret nz
    ldh a, [hJoyHeld]
    ld b, a
    ld a, [wIconKey]
    cp b
    jr z, .iconsSame
    ld hl, wHudChanged
    set 3, [hl]                 ; HUD_ICONS
.iconsSame
    xor a
    ld [wVBBandCount], a
    call ScheduleMenuBands
    call ScheduleDirtyBands
    call ScheduleNewBands
    call ScheduleSweep
    call HudBuild
    ld a, 1
    ld [wVBReady], a
    ret

; hl = frame (signed) -> hl = P(frame) = floor(frame * wSpeed / 256) mod 65536
PixelOf:
    ld b, h
    ld c, l
    ld a, [wSpeed]
    ld hl, 0
    ld e, l
    ld d, 8
.mul
    add hl, hl
    rl e
    add a
    jr nc, .skip
    add hl, bc
    jr nc, .skip
    inc e
.skip
    dec d
    jr nz, .mul
    ld l, h
    ld h, e
    ld a, [wSpeed + 1]
    and a
    jr z, .high
.addHigh
    add hl, bc
    dec a
    jr nz, .addHigh
.high
    bit 7, b
    ret z
    ; negative frame: bc was taken as frame + 65536, which adds
    ; 65536 * speed / 256 = 256 * LOW(speed) (mod 65536)
    ld a, [wSpeed]
    ld e, a
    ld a, h
    sub e
    ld h, a
    ret

; Read the joypad into hJoyHeld / hJoyPressed (PAD_* layout).
ReadJoypad:
    ld a, P1F_GET_DPAD
    ldh [rP1], a
    REPT 4
        ldh a, [rP1]
    ENDR
    cpl
    and $0F
    swap a
    ld b, a
    ld a, P1F_GET_BTN
    ldh [rP1], a
    REPT 8
        ldh a, [rP1]
    ENDR
.sampled                        ; the keys are read (tests hook this)
    cpl
    and $0F
    or b
    ld b, a
    ld a, P1F_GET_NONE
    ldh [rP1], a
    ldh a, [hJoyHeld]
    cpl
    and b
    ldh [hJoyPressed], a
    ld a, b
    ldh [hJoyHeld], a
    ret

; =============================================================================
; Chart cursors
; =============================================================================

; Apply chart_keysound events whose frame has come.
ProcessKeysoundEvents:
    ld a, [wKsDone]
    and a
    ret nz
.loop
    ld_hl_mem wKsPtr
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    ld a, [hl]                  ; type
    cp CHART_END
    jr z, .end
    sub_de_mem wNow
    bit 7, d
    jr nz, .due
    ld a, d
    or e
    ret nz                      ; frame > now
.due
    ld a, [hli]
    cp CHART_KEYSOUND
    jr nz, .skip
    ld a, [hli]                 ; combo
    call KsIndex
    cp $FF
    jr z, .skip
    push hl
    push af
    call KsDropIdx              ; set explicitly: queued scans don't matter
    pop af
    pop hl
    ld e, a
    ld d, 0
    ld a, [hl]                  ; sound
    push hl
    ld hl, wKeysounds
    add hl, de
    ld [hl], a
    ld hl, wKsAwait
    add hl, de
    ld [hl], 0
    pop hl
.skip
    ld_hl_mem wKsPtr
    call NextEvent
    st_hl_mem wKsPtr
    jr .loop
.end
    ld a, 1
    ld [wKsDone], a
    ret

; hl = chart event -> hl = next event
NextEvent:
    inc hl
    inc hl
    ld a, [hli]
    cp CHART_HOLD
    jr nz, .short
    inc hl
    inc hl
.short
    cp CHART_END
    ret z
    inc hl
    inc hl
    ret

; Load the notes whose bottom pixel is at or below pixel [wRP] + 7.
LoadNotes:
    ld a, [wLoadDone]
    and a
    ret nz
.loop
    ld a, [wLoadPending]
    and a
    jr nz, .havePending
    ; find the next note/hold event
.find
    ld_hl_mem wLoadPtr
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    ld a, [hl]
    cp CHART_END
    jp z, .end
    cp CHART_KEYSOUND
    jr nz, .found
    ld_hl_mem wLoadPtr
    call NextEvent
    st_hl_mem wLoadPtr
    jr .find
.found
    ld h, d
    ld l, e
    call PixelOf
    st_hl_mem wLoadP
    ld a, 1
    ld [wLoadPending], a
.havePending
    ; P - (band + 7) <= 0 ?
    ld a, [wLoadP]
    ld e, a
    ld a, [wLoadP + 1]
    ld d, a
    sub_de_mem wRP
    bit 7, d
    jr nz, .load
    ld a, d
    and a
    ret nz
    ld a, e
    cp 8
    ret nc
.load
    call FindFreeSlot
    ret nz                      ; table full: try again later
    push hl                     ; wSlotEnd = max(wSlotEnd, slot + 1)
    ld de, NOTE_SIZE
    add hl, de
    ld a, [wSlotEnd]
    sub l
    ld a, [wSlotEnd + 1]
    sbc h
    jr nc, .inRange
    st_hl_mem wSlotEnd
.inRange
    pop hl
    push hl
    ld_hl_mem wLoadPtr
    ld d, h
    ld e, l
    pop hl                      ; hl = slot, de = event
    ld a, ST_PENDING
    ld [hli], a                 ; NOTE_STATE
    ld [wStyleCheck], a         ; (nonzero)
    inc de
    inc de
    ld a, [de]                  ; type
    ld [hli], a                 ; NOTE_TYPE
    ld b, a
    inc de
    ld a, [de]                  ; combo / dir
    ld [hli], a                 ; NOTE_COMBO
    inc de
    ld c, a
    ld a, b
    cp CHART_HOLD
    jr nz, .tapSound
    inc de
    inc de
.tapSound
    ld a, [de]
    ld [hli], a                 ; NOTE_SOUND
    push hl
    ld_hl_mem wLoadPtr
    ld d, h
    ld e, l
    pop hl
    ld a, [de]
    ld [hli], a                 ; NOTE_FRAME
    inc de
    ld a, [de]
    ld [hli], a
    ld a, [wLoadP]
    ld [hli], a                 ; NOTE_PIX
    ld a, [wLoadP + 1]
    ld [hli], a
    ld a, b
    cp CHART_HOLD
    jr nz, .noEnd
    inc de
    inc de
    inc de                      ; end frame
    ld a, [de]
    ld [hli], a                 ; NOTE_END
    inc de
    ld a, [de]
    ld [hli], a
    push hl
    push bc
    ld h, a
    dec de
    ld a, [de]
    ld l, a
    call PixelOf
    ld d, h
    ld e, l
    pop bc
    pop hl
    ld a, e
    ld [hli], a                 ; NOTE_ENDPIX
    ld a, d
    ld [hli], a
    jr .chartAddr
.noEnd
    xor a                       ; taps and button notes: no end
    ld [hli], a
    ld [hli], a
    ld [hli], a
    ld [hli], a
.chartAddr
    ld a, [wLoadPtr]
    ld [hli], a                 ; NOTE_CHART
    ld a, [wLoadPtr + 1]
    ld [hli], a
    ld a, c
    push bc
    call KsIndex
    pop bc
    ld [hli], a                 ; NOTE_KSIDX
    ld e, a
    ld a, b
    cp CHART_HOLD
    ld a, c
    jr z, .drawCode             ; hold: the arrow of its direction (button: lane)
    and PAD_BUTTONS
    ld a, DRAW_TAP              ; D-pad tap: arrows from the combo
    jr z, .drawSet
    ld a, c                     ; button note: its lane
.drawCode
    call DrawCode
.drawSet
    ld [hl], a                  ; NOTE_DRAW
    ld a, b
    cp CHART_HOLD
    jr nz, .marked
    ld a, c
    and PAD_BUTTONS
    jr nz, .marked              ; (a button hold: never a diagonal)
    push de
    push hl
    call MarkDiagonalHead
    pop hl
    pop de
.marked
    push de
    call SetSlotBands
    pop de

    ; a combination that was waiting for its next note gets this note's sound
    ld a, e
    cp $FF
    jr z, .advance
    push de
    call KsFlushIdx             ; a queued scan may still set the entry
    pop de
    ld d, 0
    ld hl, wKsAwait
    add hl, de
    ld a, [hl]
    and a
    jr z, .advance
    ld [hl], 0
    ld_hl_mem wLoadPtr
    call EventSound
    ld hl, wKeysounds
    add hl, de
    ld [hl], a
.advance
    ld_hl_mem wLoadPtr
    call NextEvent
    st_hl_mem wLoadPtr
    xor a
    ld [wLoadPending], a
    jp .loop
.end
    ld a, 1
    ld [wLoadDone], a
    ret

; hl = NOTE or HOLD event -> a = its sound
EventSound:
    inc hl
    inc hl
    ld a, [hli]
    cp CHART_HOLD
    inc hl
    jr nz, .tap
    inc hl
    inc hl
.tap
    ld a, [hl]
    ret

; a = combo -> a = draw code: 0-3 lane of the button, else 4-7 arrow of the
; first direction (up, down, left, right), $FF none
DrawCode:
    bit PADB_SELECT, a
    jr nz, .sel
    bit PADB_START, a
    jr nz, .sta
    bit PADB_B, a
    jr nz, .b
    bit PADB_A, a
    jr nz, .a
    bit PADB_UP, a
    jr nz, .up
    bit PADB_DOWN, a
    jr nz, .down
    bit PADB_LEFT, a
    jr nz, .left
    bit PADB_RIGHT, a
    jr nz, .right
    ld a, $FF
    ret
.sel
    xor a
    ret
.sta
    ld a, 1
    ret
.b
    ld a, 2
    ret
.a
    ld a, 3
    ret
.up
    ld a, 4
    ret
.down
    ld a, 5
    ret
.left
    ld a, 6
    ret
.right
    ld a, 7
    ret

; -> hl = a free slot and Z, or NZ if none
FindFreeSlot:
    ld hl, wNotes
    ld de, NOTE_SIZE
.loop
    ld a, [hl]
    and a
    ret z
    add hl, de
    ld a, h
    cp HIGH(wNotes + NOTE_SLOTS * NOTE_SIZE)
    jr nz, .loop
    or 1
    ret

; a = combo (PAD_*) -> a = keysound index, or $FF. Keeps de, hl.
KsIndex:
    push hl
    ld c, a
    swap a
    and $0F
    ld hl, DpadStateTable
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl]
    pop hl
    cp $FF
    ret z
    ld b, a
    ld a, c
    and PAD_BUTTONS
    jr z, .tap
    ld c, 0
.bit
    rrca
    jr c, .found
    inc c
    jr .bit
.found
    ld a, b
    add a
    add a
    add c
    ret
.tap
    ld a, b
    and a
    jr z, .none
    add KS_ENTRIES - 9
    ret
.none
    ld a, $FF
    ret

; D-pad nibble (bit 0 R, 1 L, 2 U, 3 D) -> state (0 none, 1 U, 2 D, 3 L, 4 R,
; 5 UL, 6 UR, 7 DL, 8 DR), $FF for Up+Down or Left+Right.
DpadStateTable:
    db 0, 4, 3, $FF, 1, 6, 5, $FF, 2, 8, 7, $FF, $FF, $FF, $FF, $FF

; =============================================================================
; Judgment
; =============================================================================

; Holds being held (ST_HOLDING). A hold completes at its end frame, held or
; not. While its key (the direction of a D-pad hold, the button of a button
; hold) is released the hold is not broken yet: it breaks (Miss) once the key
; has been released for more than HOLD_DROPOUT frames in a row, and only if
; that release began more than HOLD_EARLY frames before the end. So a short
; dropout, or letting go in the last HOLD_EARLY frames, is fine.
; Also sets, for ProcessPresses:
;   wHoldKeys: keys of the holds still going (pressing one again resumes its
;              hold instead of being a new press)
TrackHolds:
    xor a
    ld [wHoldKeys], a

    ld hl, wNotes
.loop
    ld a, [hl]
    cp ST_HOLDING
    jp nz, .next
.holding
    slot_field NOTE_END
    ld a, [hli]
    ld e, a
    ld d, [hl]
    sub_de_mem wNow             ; de = end - now
    bit 7, d
    jr nz, .complete
    ld a, d
    or e
    jr z, .complete
    ld a, d
    and a
    jr z, .near
    ld e, $FF                   ; e = min(end - now, 255)
.near
    slot_field NOTE_COMBO
    ld a, [hl]
    ld c, a                     ; c = the key: the direction,
    and PAD_BUTTONS
    jr z, .key
    ld c, a                     ; ... or the button (not its D-pad state)
.key
    slot_field NOTE_RELEASED
    ldh a, [hJoyHeld]
    and c
    jr z, .released
    ld [hl], 0                  ; held
    jr .going
.released
    ld a, [hl]
    cp HOLD_DROPOUT + 1
    jr nc, .long                ; (stays at HOLD_DROPOUT + 1)
    inc a
    ld [hl], a
    cp HOLD_DROPOUT + 1
    jr c, .going                ; a dropout, so far
.long
    ; released for more than HOLD_DROPOUT frames since frame now - HOLD_DROPOUT:
    ; fine if that was at most HOLD_EARLY frames before the end
    ld a, e
    cp HOLD_EARLY - HOLD_DROPOUT + 1
    jr c, .going
    slot_field NOTE_STATE       ; broken
    ld [hl], ST_HOLD_END
    ld a, 1
    ld [wStyleCheck], a
    push hl
    ld a, JUDGE_MISS
    call ApplyJudgment
    pop hl
    jr .next
.going
    ld a, [wHoldKeys]
    or c
    ld [wHoldKeys], a
    jr .next
.complete
    slot_field NOTE_STATE
    ld [hl], ST_HOLD_END
    ld a, 1
    ld [wStyleCheck], a
    push hl
    ld hl, wHoldsCompleted
    call Inc16Sat
    ld de, SCORE_HOLD
    call AddScore
    call ComboInc
    ld hl, wHudChanged
    ld a, [hl]
    or HUD_SCORE | HUD_COMBO
    ld [hl], a
    pop hl
.next
    next_slot .loop
    ret

; New presses: D-pad directions that resume a hold (see ResumeHolds), a D-pad
; tap (the other newly pressed directions), then each newly pressed button
; with the whole D-pad state held at this frame (PressButton, or
; ResumeButton for a button whose hold is still going).
ProcessPresses:
    ; a new press (not one resuming a hold) starts its lane's beam normal;
    ; HitNote makes it yellow on a Great
    ld a, [wHoldKeys]
    cpl
    ld b, a
    ldh a, [hJoyPressed]
    and b
    jr z, .noNew
    ld b, a
    and PAD_DPAD
    ld a, b
    jr z, .clear
    or PAD_DPAD                 ; the D-pad is one lane
.clear
    cpl
    ld b, a
    ld a, [wBeamGreat]
    and b
    ld [wBeamGreat], a
.noNew
    ldh a, [hJoyPressed]
    and PAD_DPAD
    jr z, .buttons
    ld b, a
    ld a, [wHoldKeys]
    and b
    call nz, ResumeHolds
    ld a, [wHoldKeys]
    cpl
    ld b, a
    ldh a, [hJoyPressed]
    and PAD_DPAD
    and b
    call nz, PressDpad
.buttons
    ld b, PAD_A
.button
    ldh a, [hJoyPressed]
    and b
    jr z, .nextButton
    ldh a, [hJoyHeld]
    and PAD_DPAD
    or b
    push bc
    ld c, a
    ld a, [wHoldKeys]
    and b
    ld a, c
    jr nz, .resume
    call PressButton
    jr .pressed
.resume
    call ResumeButton
.pressed
    pop bc
.nextButton
    sla b
    bit 4, b
    jr z, .button
    ret

; a = newly pressed directions whose hold is still going (released for a
; moment). Pressing again resumes the hold: no sound, nothing judged, unless
; a new tap or hold of that direction is in its window (then it is hit).
ResumeHolds:
    ld [wPressDirs], a
    ld b, PAD_RIGHT
.loop
    ld a, [wPressDirs]
    and b
    jr z, .skip
    push bc
    call FindNote
    ld a, [wBestSlot + 1]
    and a
    jr z, .resumed
    ld h, a
    ld a, [wBestSlot]
    ld l, a
    call HitNote
.resumed
    pop bc
.skip
    sla b
    jr nc, .loop
    ret

; a = button press combo (D-pad state + one button) of a button whose hold is
; still going (released for a moment). Pressing again resumes the hold: no
; sound, nothing judged, unless a new note of that button is in its window
; (then it is hit, as PressButton would).
ResumeButton:
    call FindNote
    ld a, [wBestSlot + 1]
    and a
    jp nz, Press.hit
    ld a, PAD_BUTTONS
    ld [wFindMask], a
    ld a, [wPressCombo]
    call FindNoteMasked
    ld a, [wBestSlot + 1]
    and a
    jp nz, Press.hit
    ret

; a = button press combo (D-pad state + one button). Each lane is judged on
; its own: the D-pad part of a combination note is a tap of its own, so a
; button note is hit by its button whatever the D-pad state (B alone or
; Up+Left+B hits a LEFT+B note). The D-pad state only picks the note: one
; with that exact combo first, then the earliest with that button. The note
; found plays its own sound; with none, the real combo's keysound table entry
; plays.
PressButton:
    call FindNote
    ld a, [wBestSlot + 1]
    and a
    jp nz, Press.hit
    ld a, PAD_BUTTONS
    ld [wFindMask], a           ; only the button is compared
    ld a, [wPressCombo]
    call FindNoteMasked         ; (same combo: wPressKs stays its keysound)
    ld a, [wBestSlot + 1]
    and a
    jp nz, Press.hit
    jp Press.noNote

; a = newly pressed D-pad directions. One direction: a normal press. Several
; in the same frame: a note for all of them together (a diagonal tap) if there
; is one, otherwise each direction is pressed on its own (e.g. a Left long
; note starting together with an Up tap).
PressDpad:
    ld [wPressDirs], a
    ld b, a
    dec a
    and b
    ld a, b
    jr z, Press                 ; exactly one direction
    call FindNote
    ld a, [wBestSlot + 1]
    and a
    jr z, .each
    ld h, a
    ld a, [wBestSlot]
    ld l, a
    jp HitNote
.each
    ld b, PAD_RIGHT
.loop
    ld a, [wPressDirs]
    and b
    jr z, .skip
    push bc
    call Press
    pop bc
.skip
    sla b
    jr nc, .loop
    ret

; a = press combo. Hit the earliest pending note with that exact combo inside
; the Bad window, or play the combo's keysound table entry.
Press:
    call FindNote
    ld a, [wBestSlot + 1]
    and a
    jr z, .noNote
.hit                            ; a = HIGH(wBestSlot)
    ld h, a
    ld a, [wBestSlot]
    ld l, a
    jp HitNote
.noNote
    ld a, [wPressKs]
    cp $FF                      ; Up+Down or Left+Right
    jr nz, .tableSound
    ld a, [wPressCombo]
    and PAD_BUTTONS
    ld a, SOUND_NONE
    jp nz, PlaySound
    ld a, SOUND_SILENT
    jp PlaySound
.tableSound
    call KsFlushIdx             ; a queued scan may still change the entry
    ld a, [wPressKs]
    ld e, a
    ld d, 0
    ld hl, wKeysounds
    add hl, de
    ld a, [hl]
    jp PlaySound

; a = combo -> wBestSlot = the earliest pending note with that exact combo
; inside the Bad window (wBestSlot + 1 = 0: none); wPressCombo/wPressKs set.
FindNote:
    ld b, a
    ld a, $FF
    ld [wFindMask], a
    ld a, b
; The same, matching only the combo bits set in wFindMask (the others are
; not compared).
FindNoteMasked:
    ld [wPressCombo], a
    call KsIndex
    ld [wPressKs], a
    xor a
    ld [wBestSlot + 1], a       ; 0 = none found
    ld hl, wNotes
.loop
    ld a, [hl]
    cp ST_PENDING
    jr nz, .next
    slot_field NOTE_COMBO
    ld a, [wFindMask]
    ld c, a
    ld a, [wPressCombo]
    xor [hl]
    and c
    jr nz, .next
    ; d = now - frame, must be within -WIN_BAD..WIN_BAD
    ld a, [wNow]
    ld e, a
    ld a, [wNow + 1]
    ld d, a
    slot_field NOTE_FRAME
    ld a, e
    sub [hl]
    ld e, a
    inc hl
    ld a, d
    sbc [hl]
    ld d, a
    ld a, e
    add WIN_BAD
    ld c, a
    ld a, d
    adc 0
    jr nz, .next
    ld a, c
    cp WIN_BAD * 2 + 1
    jr nc, .next
    ; earliest frame = largest d
    ld a, [wBestSlot + 1]
    and a
    jr z, .take
    ld a, [wBestD]
    add WIN_BAD
    cp c
    jr nc, .next
.take
    ld a, e
    ld [wBestD], a
    ld a, l
    and $F0
    ld [wBestSlot], a
    ld a, h
    ld [wBestSlot + 1], a
.next
    next_slot .loop
    ret

; hl = slot, [wBestD] = now - frame. The note is hit.
HitNote:
    push hl
    ld a, [wBestD]
    ld [wLastHitOffset], a
    bit 7, a
    jr z, .abs
    cpl
    inc a
.abs
    ld b, JUDGE_GREAT
    cp WIN_GREAT + 1
    jr c, .judged
    inc b
    cp WIN_GOOD + 1
    jr c, .judged
    inc b
.judged
    ld a, b
    call ApplyJudgment
    pop hl
    push hl
    slot_field NOTE_SOUND
    ld a, [hl]
    call PlaySound
    pop hl
    push hl
    ; the lane's beam: yellow on a Great (the button of a button note,
    ; else the D-pad)
    slot_field NOTE_COMBO
    ld a, [hl]
    and PAD_BUTTONS
    jr nz, .lane
    ld a, PAD_DPAD
.lane
    ld c, a
    ld a, [wLastJudgment]
    cp JUDGE_GREAT
    ld a, [wBeamGreat]
    jr z, .great
    or c
    xor c
    jr .setLane
.great
    or c
.setLane
    ld [wBeamGreat], a
    pop hl
    push hl
    call KsAfterJudge
    pop hl
    push hl
    call DirtyNoteHead
    pop hl
    slot_field NOTE_TYPE
    ld a, [hl]
    cp CHART_HOLD
    ld b, ST_FREE
    jr nz, .state
    slot_field NOTE_RELEASED    ; (its sound has been played)
    ld [hl], 0
    ld b, ST_HOLDING
.state
    slot_field NOTE_STATE       ; (clobbers a)
    ld [hl], b
    ld a, 1
    ld [wStyleCheck], a
    ld a, b
    and a                       ; ST_FREE: an empty range
    ret nz
    jp ClearSlotBands

; Pending notes that left the window are missed.
ProcessMisses:
    ld hl, wNotes
.loop
    ld a, [hl]
    cp ST_PENDING
    jr nz, .next
    ld a, [wNow]
    ld e, a
    ld a, [wNow + 1]
    ld d, a
    slot_field NOTE_FRAME
    ld a, e
    sub [hl]
    ld e, a
    inc hl
    ld a, d
    sbc [hl]
    ld d, a                     ; de = now - frame
    bit 7, d
    jr nz, .next
    ld a, d
    and a
    jr nz, .miss
    ld a, e
    cp WIN_BAD + 1
    jr c, .next
.miss
    slot_field NOTE_STATE
    ld [hl], ST_MISSED
    ld a, 1
    ld [wStyleCheck], a
    push hl
    ld a, JUDGE_MISS
    call ApplyJudgment
    pop hl
    push hl
    call KsAfterJudge
    pop hl
.next
    next_slot .loop
    ret

; Free judged notes that have scrolled below the judgment line.
FreeNotes:
    ld hl, wNotes
    st_hl_mem wLastUsed
.loop
    ld a, [hl]
    cp ST_MISSED
    jr c, .used
    slot_field NOTE_PIX
    ld a, [hli]
    add 7
    ld e, a
    ld a, [hl]
    adc 0
    ld d, a                     ; de = top pixel of the head
    slot_field NOTE_TYPE
    ld a, [hl]
    cp CHART_HOLD
    jr nz, .top
    slot_field NOTE_ENDPIX
    ld a, [hli]
    add 4
    ld e, a
    ld a, [hl]
    adc 0
    ld d, a                     ; hold: top of the body
.top
    sub_de_mem wNowP
    bit 7, d
    jr z, .used
    slot_field NOTE_STATE
    ld [hl], ST_FREE
    call ClearSlotBands
.used
    slot_field NOTE_STATE
    ld a, [hl]
    and a
    jr z, .next
    st_hl_mem wLastUsed
.next
    next_slot .loop
    ld_hl_mem wLastUsed
    ld de, NOTE_SIZE
    add hl, de
    st_hl_mem wSlotEnd
    ret

; [hl] (dw) += 1, stopping at 65535. Keeps de.
Inc16Sat:
    inc [hl]
    ret nz
    inc hl
    inc [hl]
    ret nz
    dec [hl]                    ; was $FFFF: back to it
    dec hl
    dec [hl]
    ret

; a = judgment. Updates score, combo, counters and the HUD.
ApplyJudgment:
    ld [wLastJudgment], a
    cp JUDGE_MISS
    jr nz, .notMiss
    ld hl, wIdleMiss            ; for the auto-pause: count up to 2
    bit 1, [hl]
    jr nz, .notMiss
    inc [hl]
.notMiss
    ld e, a
    ld d, 0
    ld hl, wJudgeCounts - 2
    add hl, de
    add hl, de
    call Inc16Sat
    ld a, JUDGE_SHOW
    ld [wJudgeTimer], a
    ld hl, wHudChanged
    ld a, [hl]
    or HUD_SCORE | HUD_COMBO | HUD_JUDGE
    ld [hl], a
    ld a, e
    cp JUDGE_GREAT
    jr nz, .notGreat
    ld de, SCORE_GREAT
    call AddScore
    jr ComboInc
.notGreat
    cp JUDGE_GOOD
    jr nz, .notGood
    ld de, SCORE_GOOD
    call AddScore
    jr ComboInc
.notGood
    cp JUDGE_BAD
    jr nz, ComboReset
    ld de, SCORE_BAD
    call AddScore
    ; fall through: Bad and Miss break the combo
ComboReset:
    xor a
    ld hl, wCombo
    ld [hli], a
    ld [hl], a
    ld hl, wComboBCD
    ld [hli], a
    ld [hl], a
    ret

ComboInc:
    ld hl, wCombo
    inc [hl]
    jr nz, .max
    inc hl
    inc [hl]
.max
    ld a, [wMaxCombo]           ; wMaxCombo = max(wMaxCombo, wCombo)
    ld e, a
    ld a, [wCombo]
    ld l, a
    sub e
    ld a, [wMaxCombo + 1]
    ld e, a
    ld a, [wCombo + 1]
    ld h, a
    sbc e
    jr c, .bcd
    st_hl_mem wMaxCombo
.bcd
    ld hl, wComboBCD
    ld a, [hli]
    cp $99
    jr nz, .add
    ld a, [hl]
    cp $99
    ret z                       ; 9999 shown at most
.add
    ld hl, wComboBCD
    ld a, [hl]
    add 1
    daa
    ld [hli], a
    ld a, [hl]
    adc 0
    daa
    ld [hl], a
    ret

; de = BCD points to add to the 8-digit BCD score.
AddScore:
    ld hl, wScore
    ld a, [hl]
    add e
    daa
    ld [hli], a
    ld a, [hl]
    adc d
    daa
    ld [hli], a
    ld a, [hl]
    adc 0
    daa
    ld [hli], a
    ld a, [hl]
    adc 0
    daa
    ld [hl], a
    ret

; a = sound ID: remember it for tests, then ask the audio driver.
PlaySound:
    ld [wLastSoundRequest], a
    ld hl, wSoundRequests
    inc [hl]
    jp AudioPlaySound

; hl = judged slot. Its combination's keysound entry becomes the sound of the
; next note with the same combination in the chart (scanning at most
; KS_SCAN_MAX events; past that, the entry waits for that note to be loaded).
; A rare combination can mean a long scan, so only KS_SCAN_NOW events are
; scanned at once; the rest of the scan is queued and runs KS_SCAN_FRAME
; events per frame (KsQueueStep). The result is the same: the scan only reads
; the chart, and everything that reads or sets an entry first finishes (or
; drops) the queued scans of that entry (KsFlushIdx / KsDropIdx).
; Events are matched by their combo byte: chart notes have 0 or 1 button and
; never opposite directions, so equal combos <=> equal keysound index.
KsAfterJudge:
    slot_field NOTE_KSIDX
    ld a, [hl]
    cp $FF
    ret z
    push hl
    call KsFlushIdx             ; an older scan of this entry ends first
    pop hl
    slot_field NOTE_KSIDX
    ld a, [hl]
    ld [wScanKs], a
    slot_field NOTE_COMBO
    ld c, [hl]
    slot_field NOTE_CHART
    ld a, [hli]
    ld h, [hl]
    ld l, a
    inc hl
    inc hl                      ; its type byte
    ld b, KS_SCAN_MAX
    ld d, KS_SCAN_NOW
    call KsScan
    jr nc, KsResult
    ; not decided yet: queue it (full: the oldest one finishes now)
    ld a, [wKsQCount]
    cp KSQ_MAX
    jr c, .room
    push hl
    push bc
    ld a, [wScanKs]
    push af
    ld hl, wKsQ
    ld d, 0
    call KsRunEntry
    pop af
    ld [wScanKs], a
    pop bc
    pop hl
.room
    ld a, [wKsQCount]
    ld e, a
    inc a
    ld [wKsQCount], a
    push hl
    ld a, e                     ; de = wKsQ + count * KSQ_SIZE
    ASSERT KSQ_SIZE == 5
    add a
    add a
    add e
    ld e, a
    ld d, 0
    ld hl, wKsQ
    add hl, de
    pop de
    ld a, e
    ld [hli], a                 ; event (type byte)
    ld a, d
    ld [hli], a
    ld a, b
    ld [hli], a                 ; events left
    ld a, c
    ld [hli], a                 ; combo
    ld a, [wScanKs]
    ld [hl], a                  ; keysound index
    ret

; Scan result a (KsScan) for entry [wScanKs]; hl = the note found.
KsResult:
    and a
    jr z, .found
    dec a
    ret nz                      ; chart end: the entry stays
    ld a, [wScanKs]             ; none nearby: take it when that note is loaded
    ld e, a
    ld d, 0
    ld hl, wKsAwait
    add hl, de
    ld [hl], 1
    ret
.found
    ld a, [hli]                 ; type
    inc hl
    cp CHART_HOLD
    jr nz, .sound
    inc hl
    inc hl
.sound
    ld b, [hl]
    ld a, [wScanKs]
    ld e, a
    ld d, 0
    ld hl, wKeysounds
    add hl, de
    ld [hl], b
    ld hl, wKsAwait
    add hl, de
    ld [hl], 0
    ret

; hl = type byte of the last event scanned, b = events left (1-255),
; c = combo, d = events to scan now (0 = 256).
; -> carry: not decided (hl, b updated; d = 0). No carry: a = 0 found (hl =
; its type byte), 1 none in KS_SCAN_MAX events, 2 chart end; d = budget left.
KsScan:
.loop
    ld a, [hl]
    cp CHART_HOLD
    ld a, 5                     ; NOTE / KEYSOUND: 5 bytes, HOLD 7
    jr nz, .advance
    ld a, 7
.advance
    add l
    ld l, a
    jr nc, .type
    inc h
.type
    ld a, [hli]
    cp CHART_KEYSOUND
    jr nc, .ksOrEnd
    ld a, [hld]                 ; combo / direction
    cp c
    jr z, .found
.next
    dec b
    jr z, .none
    dec d
    jr nz, .loop
    scf
    ret
.ksOrEnd
    dec hl
    inc a                       ; CHART_END = $FF
    jr nz, .next
    ld a, 2
    and a
    ret
.found
    xor a
    ret
.none
    ld a, 1
    and a
    ret
    ASSERT CHART_NOTE < CHART_KEYSOUND && CHART_HOLD < CHART_KEYSOUND && CHART_END == $FF

; hl = queue entry, d = events to scan (0 = to the end). Runs it; if it is
; decided, applies the result and removes the entry (the later ones move
; down: hl then points at the next one). -> carry if it is still undecided.
KsRunEntry:
    push hl
    ld a, [hli]
    ld e, a
    ld a, [hli]
    push af
    ld a, [hli]
    ld b, a
    ld a, [hli]
    ld c, a
    ld a, [hl]
    ld [wScanKs], a
    pop af
    ld h, a
    ld l, e
    call KsScan
    ld e, d                     ; budget left
    jr nc, .decided
    ld d, h                     ; store the resume point
    ld a, l
    pop hl
    ld [hli], a
    ld [hl], d
    inc hl
    ld [hl], b
    dec hl
    dec hl
    ld d, 0
    scf
    ret
.decided
    push de
    call KsResult
    pop de
    pop hl
    push de
    call KsRemove
    pop de
    ld d, e
    and a
    ret

; hl = queue entry: remove it (keeps hl).
KsRemove:
    push hl
    ld d, h
    ld e, l
    ld bc, KSQ_SIZE
    add hl, bc                  ; hl = next entry, de = this one
    ld a, LOW(wKsQ + KSQ_MAX * KSQ_SIZE)
    sub l
    ld b, a                     ; bytes from the next entry to the end
    jr z, .copied
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
.copied
    ld hl, wKsQCount
    dec [hl]
    pop hl
    ret
    ASSERT HIGH(wKsQ) == HIGH(wKsQ + KSQ_MAX * KSQ_SIZE), "queue in one page"

; Once per frame: run the queued scans, KS_SCAN_FRAME events in all.
KsQueueStep:
    ld a, [wKsQCount]
    and a
    ret z
    ld d, KS_SCAN_FRAME
    ld hl, wKsQ
.entry
    call KsRunEntry
    ret c                       ; budget used up
    ld a, d
    and a
    ret z
    ld a, [wKsQCount]
    and a
    jr nz, .entry
    ret

; a = keysound index: finish its queued scans now (oldest first), so the
; entry can be read or changed.
KsFlushIdx:
    ld e, a
    ld a, [wKsQCount]
    and a
    ret z
    ld c, a                     ; entries to look at
    ld a, e
    ld hl, wKsQ
.entry
    push af
    push bc
    ld de, 4
    add hl, de
    cp [hl]
    ld de, -4
    add hl, de
    jr nz, .skip
    ld d, 0                     ; to the end: decided
    call KsRunEntry             ; (removed: hl = the next one)
    pop bc
    pop af
    jr .counted
.skip
    ld de, KSQ_SIZE
    add hl, de
    pop bc
    pop af
.counted
    dec c
    jr nz, .entry
    ret

; a = keysound index: drop its queued scans (the entry is set explicitly).
KsDropIdx:
    ld e, a
    ld a, [wKsQCount]
    and a
    ret z
    ld c, a
    ld hl, wKsQ + 4
.entry
    ld a, [hl]
    cp e
    jr nz, .skip
    push bc
    push de
    ld de, -4
    add hl, de
    call KsRemove
    ld de, 4
    add hl, de
    pop de
    pop bc
    jr .counted
.skip
    ld a, l
    add KSQ_SIZE
    ld l, a
.counted
    dec c
    jr nz, .entry
    ret

; hl = slot: redraw the bands its head covers (the head disappears).
; hl = anywhere in a loaded slot: set its band range in wSlotBands, the
; bands RenderBand may draw something of it into. A band at pixel B gets
; its head for B in [P - 8, P + 8] and a hold's body for B in
; [P - 3, endP + 5]: so lo = the band of P - 8, and the count of bands from
; there to the band of P + 8 (a hold: of max(P + 8, endP + 5)), plus 1,
; 255 at most (then RenderBand also takes band - lo = 255, see its scan).
; Keeps hl.
SetSlotBands:
    push hl
    slot_field NOTE_PIX
    ld a, [hli]
    sub 8
    ld e, a
    ld a, [hl]
    sbc 0
    ld d, a                     ; de = P - 8
    ld bc, 16                   ; bc = top - (P - 8): a head, 16
    slot_field NOTE_TYPE
    ld a, [hl]
    cp CHART_HOLD
    jr nz, .span
    slot_field NOTE_ENDPIX      ; a hold: endP + 5 - (P - 8) (mod 65536)
    ld a, [hli]
    add 5
    ld c, a
    ld a, [hl]
    adc 0
    ld b, a                     ; bc = endP + 5
    ld a, c
    sub e
    ld c, a
    ld a, b
    sbc d
    ld b, a
    ld a, c                     ; at least 16
    sub 16
    ld a, b
    sbc 0
    jr nc, .span
    ld bc, 16
.span
    ld a, e                     ; bands from lo to the top: ((P - 8) & 7 + span) / 8
    and 7
    add c
    ld c, a
    ld a, b
    adc 0
    ld b, a
    REPT 3
        srl b
        rr c
    ENDR
    ld a, b                     ; count = bands + 1, at most 255
    and a
    ld a, 255
    jr nz, .count
    ld a, c
    cp 254
    ld a, 255
    jr nc, .count
    ld a, c
    inc a
.count
    REPT 3                      ; lo = bits 3-10 of P - 8
        srl d
        rr e
    ENDR
    ld c, a
    pop hl
    push hl
    call SlotBandsAddr
    ld a, e
    ld [hli], a
    ld [hl], c
    pop hl
    ret

; hl = anywhere in a slot that was freed: an empty band range. Keeps hl.
ClearSlotBands:
    push hl
    call SlotBandsAddr
    inc l
    ld [hl], 0                  ; count 0: never in range
    pop hl
    ret

; hl = anywhere in a slot -> hl = its entry in wSlotBands (lo, count)
SlotBandsAddr:
    ld a, h
    sub HIGH(wNotes)            ; (wNotes is page aligned)
    swap a
    add a                       ; index * 2, high bits
    ld b, a
    ld a, l
    and $F0
    rrca
    rrca
    rrca                        ; index * 2, low bits
    or b
    ld l, a
    ld h, HIGH(wSlotBands)
    ret

DirtyNoteHead:
    slot_field NOTE_PIX
    ld a, [hli]
    ld h, [hl]
    ld l, a
    push hl
    ld a, l
    and $F8
    ld l, a
    call AddDirty
    pop hl
    ld de, 7
    add hl, de
    ld a, l
    and $F8
    ld l, a
    ; fall through
; hl = band pixel: queue it to be drawn again (no duplicates).
AddDirty:
    ld a, [wDirtyCount]
    ld b, a
    ld de, wDirtyList
    and a
    jr z, .append
.check
    ld a, [de]
    inc de
    cp l
    ld a, [de]
    inc de
    jr nz, .differ
    cp h
    ret z
.differ
    dec b
    jr nz, .check
    ld a, [wDirtyCount]
    cp DIRTY_MAX
    ret nc
.append
    ld a, l
    ld [de], a
    inc de
    ld a, h
    ld [de], a
    ld hl, wDirtyCount
    inc [hl]
    ret

; =============================================================================
; Band scheduling and drawing
; =============================================================================

; Redraw queued bands that are drawn already and still on screen (max 2/frame).
ScheduleDirtyBands:
    ld a, [wDirtyCount]
    and a
    ret z
    ld c, a
    ld hl, wDirtyList
    ld de, wDirtyTmp
    sla c
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    ld a, [wDirtyCount]
    ld [wDirtyTmpCount], a
    xor a
    ld [wDirtyCount], a
    ld hl, wDirtyTmp
.entry
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    push hl
    push de
    ; drawn already: band < wNextBandP
    sub_de_mem wNextBandP
    ld a, d
    pop de
    bit 7, a
    jr z, .drop
    push de
    ; still visible: band + 7 >= P(next)
    ld a, e
    add 7
    ld e, a
    ld a, d
    adc 0
    ld d, a
    sub_de_mem wNextP
    ld a, d
    pop hl
    bit 7, a
    jr nz, .drop
    ld a, [wVBBandCount]
    cp 2
    jr nc, .requeue
    call RenderBandToSlot
    jr .drop
.requeue
    call AddDirty
.drop
    pop hl
    ld a, [wDirtyTmpCount]
    dec a
    ld [wDirtyTmpCount], a
    jr nz, .entry
    ret

; Hold bodies change style when the head is hit (bright), and when the hold
; is missed, broken or done (dimmed). wHoldStyle keeps the style each slot's
; hold was last drawn with; when it changes, the hold's bands that are drawn
; and visible are drawn again, bottom up, with the upload slots the other
; bands leave free (one hold at a time, so up to ~8 frames for a long body).
; The slots are only looked at after a note changed state (wStyleCheck).
ScheduleSweep:
    ld a, [wSweepOn]
    and a
    jr nz, .run
    ld a, [wStyleCheck]
    and a
    ret z
    xor a
    ld [wStyleCheck], a
    ld hl, wNotes
.slot
    ld a, [hl]
    and a
    jr z, .next
    ld b, a
    slot_field NOTE_TYPE
    ld a, [hl]
    cp CHART_HOLD
    jr nz, .next
    ld a, b
    call HoldStyle
    ld b, a
    push hl                     ; de = wHoldStyle + slot index
    ld a, l
    and $F0
    sub LOW(wNotes)
    ld e, a
    ld a, h
    sbc HIGH(wNotes)
    ld d, a
    REPT 4
        srl d
        rr e
    ENDR
    ld hl, wHoldStyle
    add hl, de
    ld d, h
    ld e, l
    pop hl
    ld a, [de]
    cp b
    jr z, .next
    ld a, b
    ld [de], a
    and a
    jr z, .next                 ; style 0: a new note, drawn that way already
    ld a, 1                     ; look again once this sweep is done
    ld [wStyleCheck], a
    jr StartSweep
.next
    next_slot .slot
    ret
.run
    ld a, [wVBBandCount]
    cp 2
    ret nc
    ld a, [wSweepEnd]           ; done when past the end
    ld e, a
    ld a, [wSweepEnd + 1]
    ld d, a
    sub_de_mem wSweepP
    bit 7, d
    jr nz, .done
    ld a, [wSweepP]             ; still visible: band + 7 >= P(next)
    add 7
    ld e, a
    ld a, [wSweepP + 1]
    adc 0
    ld d, a
    sub_de_mem wNextP
    bit 7, d
    jr nz, .skip
    ld_hl_mem wSweepP
    call RenderBandToSlot
.skip
    ld_hl_mem wSweepP
    ld de, 8
    add hl, de
    st_hl_mem wSweepP
    jr .run
.done
    xor a
    ld [wSweepOn], a
    ret

; hl = hold slot: sweep its bands from max(P + 4, P(next)) up to
; min(endP + 5, the last band drawn).
StartSweep:
    slot_field NOTE_PIX
    ld a, [hli]
    add 4
    ld c, a
    ld a, [hl]
    adc 0
    ld b, a
    ld a, [wNextP]
    ld e, a
    ld a, [wNextP + 1]
    ld d, a
    ld a, c
    sub e
    ld a, b
    sbc d
    bit 7, a
    jr z, .startSet
    ld b, d
    ld c, e
.startSet
    ld a, c
    and $F8
    ld [wSweepP], a
    ld a, b
    ld [wSweepP + 1], a
    slot_field NOTE_ENDPIX
    ld a, [hli]
    add 5
    ld c, a
    ld a, [hl]
    adc 0
    ld b, a
    ld a, [wNextBandP]
    sub 8
    ld e, a
    ld a, [wNextBandP + 1]
    sbc 0
    ld d, a
    ld a, e
    sub c
    ld a, d
    sbc b
    bit 7, a
    jr z, .endSet
    ld b, d
    ld c, e
.endSet
    ld a, c
    and $F8
    ld [wSweepEnd], a
    ld a, b
    ld [wSweepEnd + 1], a
    ld a, 1
    ld [wSweepOn], a
    jp ScheduleSweep.run

; Draw new bands up to LOOKAHEAD pixels above the top of the screen.
ScheduleNewBands:
.loop
    ld a, [wVBBandCount]
    cp 2
    ret nc
    ; need = wNextBandP - (P(next) + JUDGE_LINE + LOOKAHEAD) <= 0
    ld a, [wNextBandP]
    ld e, a
    ld a, [wNextBandP + 1]
    ld d, a
    sub_de_mem wNextP
    ld a, e
    sub JUDGE_LINE + LOOKAHEAD
    ld e, a
    ld a, d
    sbc 0
    ld d, a
    bit 7, a
    jr nz, .need
    or e
    ret nz
.need
    ld_hl_mem wNextBandP
    st_hl_mem wRP
    call LoadNotes
    call BeatLineFor
    push af
    ld_hl_mem wNextBandP
    call BandRow
    ld e, a
    ld d, 0
    ld hl, wRowBeat
    add hl, de
    pop af
    ld [hl], a
    ld_hl_mem wNextBandP
    call RenderBandToSlot
    ld_hl_mem wNextBandP
    ld de, 8
    add hl, de
    st_hl_mem wNextBandP
    jr .loop

; hl = band pixel -> a = map row
BandRow:
    ld a, l
    cpl
    inc a
    rrca
    rrca
    rrca
    and 31
    ret

; wBeatPos += a 8ths (1-255)
LineForward:
    ld b, a
.eighth
    ld hl, wBeatPos
    ld de, wEighthStep
    ld c, 4
    and a
.add
    ld a, [de]
    adc [hl]
    ld [hli], a
    inc de
    dec c
    jr nz, .add
    dec b
    jr nz, .eighth
    ret

; Beat or bar line in band [wRP] (bands drawn in order) -> a = tile line (+
; BAR_LINE), or $FF: none.
BeatLineFor:
    ld a, [wBeatOn]
    and a
    ld a, $FF
    ret z
.loop
    ld a, [wBeatPos + 2]
    ld e, a
    ld a, [wBeatPos + 3]
    ld d, a
    sub_de_mem wRP
    bit 7, d
    jr z, .notBehind
    ; the line is below this band: next line
    ld_hl_mem wMeterPtr
    ld a, [hli]
    push hl
    call LineForward
    pop hl
    ld a, [hl]                  ; the end of the bar?
    and a
    ld a, 0
    jr nz, .lineSet
    inc hl                      ; -> the next meter
    ld a, [wMeterBars]
    and a
    jr z, .sameMeter
    dec a
    ld [wMeterBars], a
    jr nz, .sameMeter
    call StartMeter
.sameMeter
    ld_hl_mem wMeterBar
    ld a, BAR_LINE
.lineSet
    ld [wBeatBar], a
    st_hl_mem wMeterPtr
    jr .loop
.notBehind
    ld a, d
    and a
    ld a, $FF
    ret nz
    ld a, e
    cp 8
    ld a, $FF
    ret nc
    ld a, 7
    sub e
    ld hl, wBeatBar
    or [hl]
    ret

; hl = band pixel. Draw it into the next staging buffer and queue the upload.
RenderBandToSlot:
    st_hl_mem wRP
    call BandRow
    ld [wRRow], a
    ld e, a
    ld d, 0
    ld hl, wRowBeat
    add hl, de
    ld a, [hl]
    ld [wRBeat], a
    ld a, [wVBBandCount]
    and a
    ld hl, wStage
    jr z, .slot0
    ld hl, wStage + BAND_BYTES
.slot0
    st_hl_mem wRDest
    call RenderBand

    ; queue entry: src hi/lo, vbk, dst hi/lo, map hi/lo, 11 attributes
    ld a, [wVBBandCount]
    ld hl, wVBBands
    and a
    jr z, .entry0
    ld hl, wVBBands + VB_BAND_SIZE
.entry0
    ld a, [wRDest + 1]
    ld [hli], a
    ld a, [wRDest]
    ld [hli], a
    ld a, [wRRow]
    ld c, a
    cp BANK0_ROWS
    ld a, 0
    jr c, .bank
    inc a
.bank
    ld [hli], a
    ld b, a                     ; 1 = bank 1
    push hl
    ld a, c
    add a
    ld e, a
    ld d, 0
    ld hl, RowTileAddr
    add hl, de
    ld a, [hli]
    ld e, a
    ld d, [hl]
    pop hl
    ld a, d
    ld [hli], a
    ld a, e
    ld [hli], a
    ; map address $9800 + row * 32
    ld a, c
    srl a
    srl a
    srl a
    add HIGH(MAP0)
    ld [hli], a
    ld a, c
    swap a
    add a
    and $E0
    ld [hli], a
    ld a, b
    and a
    ld b, 0
    jr z, .attrs
    ld b, ATTR_BANK1
.attrs
    ld de, wRPal
    ld c, LANE_COLS
.attr
    ld a, [de]
    inc de
    or b
    ld [hli], a
    dec c
    jr nz, .attr
    ld hl, wVBBandCount
    inc [hl]
    ret

RowTileAddr:
FOR R, 32
    IF R < BANK0_ROWS
        dw $8000 + R * BAND_BYTES
    ELSE
        dw $8000 + (R - BANK0_ROWS) * BAND_BYTES
    ENDC
ENDR

; Draw band [wRP] into [wRDest] (11 tiles). Out: wRPal = tile palettes.
RenderBand:
    ld a, [wPauseState]         ; a row of the pause menu?
    cp PAUSE_MENU
    jr nz, .lanes
    ld a, [wMenuTop]
    ld e, a
    ld a, [wMenuTop + 1]
    ld d, a
    sub_de_mem wRP
    ld a, d
    and a
    jr nz, .lanes
    ld a, e
    cp MENU_ROWS * 8
    jr nc, .lanes
    rrca
    rrca
    rrca
    jp RenderMenuRow
.lanes
    ; --- collect what touches this band
    xor a
    ld [wRItemCount], a
    ld hl, wRHeadBits
    ld b, 7                     ; wRHeadBits, wRBodyBits, wRBtnBodies
    call MemFill
    ld a, [wSongActive]
    and a
    jp z, .collected
    ; c = the band's index (bits 3-10 of wRP), b = slots to look at (up to
    ; wSlotEnd); a slot is examined only when the band is in its range
    ; (wSlotBands: (band - lo) & 255 < count, see SetSlotBands)
    ld a, [wRP + 1]
    ld b, a
    ld a, [wRP]
    REPT 3
        srl b
        rra
    ENDR
    ld c, a
    ld a, [wSlotEnd + 1]
    sub HIGH(wNotes)            ; (wNotes is page aligned)
    swap a
    ld b, a
    ld a, [wSlotEnd]
    swap a
    and $0F
    or b
    ld b, a                     ; (wSlotEnd - wNotes) / NOTE_SIZE, 1-64
    ld hl, wSlotBands
.scan
    ld a, c
    sub [hl]
    inc l
    cp [hl]
    jr c, .candidate
    jr z, .maybe
.scanNext
    inc l
    dec b
    jr nz, .scan
    jp .collected
.maybe                          ; band - lo = count: in range only for count
    ld a, [hl]                  ; 255 (a hold over 255 bands or more)
    inc a
    jr nz, .scanNext
.candidate
    push bc
    push hl
    ld a, l                     ; the slot: wNotes + index * NOTE_SIZE
    and $FE                     ; (index * 2)
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, wNotes
    add hl, de
    call .slot
    pop hl
    pop bc
    jr .scanNext

; hl = a slot: add its draw items for this band
.slot
    ld a, [hl]
    and a
    jp z, .nextSlot
    ld [wRState], a
    cp ST_PENDING
    jr z, .head
    cp ST_MISSED
    jr nz, .body
.head
    slot_field NOTE_PIX
    ld a, [hli]
    ld e, a
    ld d, [hl]
    sub_de_mem wRP              ; de = bottom pixel - band
    ld a, e
    add 8
    ld c, a
    ld a, d
    adc 0
    jr nz, .body
    ld a, c
    cp 17                       ; -8..8: +-8 adds just the gap row
    jr nc, .body
    ld c, e
    push hl
    call AddNoteHeads
    pop hl
.body
    slot_field NOTE_TYPE
    ld a, [hl]
    cp CHART_HOLD
    jp nz, .nextSlot
    ; lo = P + 4 - band; needs lo <= 7
    slot_field NOTE_PIX
    ld a, [hli]
    add 4
    ld e, a
    ld a, [hl]
    adc 0
    ld d, a
    sub_de_mem wRP
    ld a, 7
    bit 7, d
    jr nz, .loSet
    ld a, d
    and a
    jp nz, .nextSlot
    ld a, e
    cp 8
    jp nc, .nextSlot
    ld a, 7
    sub e
.loSet
    ld [wRLmax], a
    ; hi = endP + 5 - band (the cap's top row); needs hi >= 0
    slot_field NOTE_ENDPIX
    ld a, [hli]
    add 5
    ld e, a
    ld a, [hl]
    adc 0
    ld d, a
    sub_de_mem wRP
    bit 7, d
    jp nz, .nextSlot
    ld a, d
    and a
    jr nz, .hiAbove
    ld a, e
    cp 8
    jr nc, .hiOver
    ld a, 7
    sub e
    ld [wRLmin], a
    ld [wRCap], a               ; line of the cap's top row
    jr .addBody
.hiOver
    cp 10
    jr nc, .hiAbove
    ld a, 7
    sub e
    ld [wRCap], a               ; -1 / -2: the cap's lower rows are in the band
    xor a
    ld [wRLmin], a
    jr .addBody
.hiAbove
    xor a
    ld [wRLmin], a
    ld a, $80                   ; no cap row in this band
    ld [wRCap], a
.addBody
    slot_field NOTE_PIX         ; pattern phase = ~P & 7, in lmin's high nibble
    ld a, [hl]
    cpl
    and 7
    swap a
    ld b, a
    ld a, [wRLmin]
    or b
    ld [wRLmin], a
    ld a, [wRState]
    call HoldStyle
    add a
    add a
    ld b, a
    slot_field NOTE_DRAW
    ld a, [hl]
    and $0F                     ; (not the head's diagonal)
    cp 4
    jr nc, .dpadBody
    add BTN_BODY_CODE           ; button lane: BTN_BODY_CODE + style * 4 + lane
    add b
    ld b, a
    push hl
    call AddBtnBodyItem
    pop hl
    jr .nextSlot
.dpadBody
    cp 6                        ; Left / Right: always the rail on its side
    jr c, .bodyCode
    ld c, a
    ld a, b
    add RAIL_CODES              ; left (6): variant 1, the left rail
    bit 0, c
    jr z, :+
    add RAIL_CODES              ; right (7): variant 2, the right rail
:
    ld b, a
    ld a, c
.bodyCode
    add BODY_CODE - 4           ; arrow 4-7 -> body BODY_CODE + style * 4 + dir
    add b
    ld b, a
    push hl
    call AddBodyItem
    pop hl
.nextSlot
    ret
.collected
    call SplitBodies

    ; --- palettes of the 3 D-pad tiles: the arrows' color, else the bodies'
    ld hl, wRHeadBits
    ld de, wRPal
    ld b, 3
.pal
    ld a, [hli]
    and a
    jr nz, .palBits
    push hl
    inc hl
    inc hl
    ld a, [hl]                  ; wRBodyBits, same column
    pop hl
.palBits
    ld c, PAL_LR
    bit 2, a
    jr nz, .palSet
    ld c, PAL_UP
    bit 0, a
    jr nz, .palSet
    ld c, PAL_DOWN
    bit 1, a
    jr nz, .palSet
    ld c, PAL_DPAD_IDLE
.palSet
    ld a, c
    ld [de], a
    inc de
    dec b
    jr nz, .pal
    ld hl, LaneColPal + 3       ; button lanes: fixed
    ld bc, LANE_COLS - 3
    call MemCopy

    ; --- background: lane template, then the beat line
    ld_hl_mem wRDest
    ld de, LaneTemplate
    ld c, LANE_COLS
.col
    ld a, [de]
    ld b, a
    inc de
    ld a, [de]
    inc de
    REPT 8
        ld [hl], b
        inc l                   ; (the tiles are 16-byte aligned)
        ld [hli], a
    ENDR
    dec c
    jr nz, .col
    ld a, [wRBeat]
    cp $FF
    jr z, .noBeat
    ld b, BEAT_DOTS             ; a line: over that tile line of every
    bit 3, a                    ; column (plane 0: color 0 -> 1)
    jr z, .dots
    ld b, $FF
.dots
    ASSERT BAR_LINE == 1 << 3
    and 7
    add a
    ld e, a
    ld d, 0
    ld_hl_mem wRDest
    add hl, de
    ld e, 16
    ld c, LANE_COLS
.beat
    ld a, [hl]
    or b
    ld [hl], a
    add hl, de
    dec c
    jr nz, .beat
.noBeat

    ; --- hold bodies, then heads on top
    ld a, [wRItemCount]
    and a
    ret z
    ld hl, wRItems
    ld b, a
.bodies
    ld a, [hl]
    cp BODY_CODE
    jr c, .notBody
    push hl
    push bc
    call DrawBody
    pop bc
    pop hl
.notBody
    inc hl
    inc hl
    inc hl
    inc hl
    dec b
    jr nz, .bodies

    ; D-pad notes over hold bodies: clear the body around them (1-px gap)
    ld a, [wRBodyBits + 1]
    ld b, a
    ld a, [wRBodyBits + 2]
    or b
    jr z, .noGaps
    ld hl, wRItems
    ld a, [wRItemCount]
    ld b, a
.gaps
    ld a, [hli]
    cp 4
    jr c, .noGap
    cp BODY_CODE
    jr nc, .noGap
    push hl
    push bc
    ld a, [hl]
    call ClearGap
    pop bc
    pop hl
.noGap
    inc hl
    inc hl
    inc hl
    dec b
    jr nz, .gaps
.noGaps

    ; button notes over button hold bodies of their lane: the same
    ld a, [wRBtnBodies]
    and a
    jr z, .noBtnGaps
    ld hl, wRItems
    ld a, [wRItemCount]
    ld b, a
.btnGaps
    ld a, [hli]
    cp 4
    jr nc, .noBtnGap
    push hl
    push bc
    ld c, a                     ; lane
    ld e, a
    ld d, 0
    ld hl, LaneBits
    add hl, de
    ld a, [wRBtnBodies]
    and [hl]
    pop bc
    pop hl
    jr z, .noBtnGap
    push hl
    push bc
    ld c, e
    ld a, [hl]
    call ClearBtnGap
    pop bc
    pop hl
.noBtnGap
    inc hl
    inc hl
    inc hl
    dec b
    jr nz, .btnGaps
.noBtnGaps

    ld hl, wRItems
    ld a, [wRItemCount]
    ld b, a
.heads
    ld a, [hl]
    cp BODY_CODE
    jr nc, .notHead
    push hl
    push bc
    call DrawHead
    pop bc
    pop hl
.notHead
    inc hl
    inc hl
    inc hl
    inc hl
    dec b
    jr nz, .heads
    ret

; hl = slot of a pending or missed note, c = bottom pixel - band (-8..8).
; Adds its head: a button note's lane (only: its D-pad state is not drawn,
; the D-pad part of a combination note is a tap of its own), a hold's arrow,
; a tap's arrow. Two directions (always perpendicular) make one diagonal
; arrow. At d = +-8 only the D-pad note's gap row is in this band.
AddNoteHeads:
    ld a, c
    ld [wRHeadD], a
    slot_field NOTE_DRAW
    ld a, [hl]
    cp DRAW_TAP
    jr z, .tap
    cp $FF
    ret z
    ld b, a
    cp 4
    jr c, .button
    cp $10
    jp c, AddHeadItem           ; hold: just its arrow
    swap a                      ; hold starting during another one: its diagonal
    and $0F
    ld b, a
    jp AddHeadItem
.button                         ; (at d = +-8 just its gap row, see ClearBtnGap)
    jp AddHeadItem
.tap
    slot_field NOTE_COMBO
    ld a, [hl]
    and PAD_DPAD
    ld b, a
    and PAD_UP | PAD_DOWN
    jr z, .single
    ld a, b
    and PAD_LEFT | PAD_RIGHT
    jr z, .single
    ld a, [wRHeadD]             ; diagonal: arrow code 8-11
    ld c, a
    ld a, 8
    bit PADB_DOWN, b
    jr z, .wedgeUp
    add 2
.wedgeUp
    bit PADB_RIGHT, b
    jr z, .wedgeLeft
    inc a
.wedgeLeft
    ld b, a
    jp AddHeadItem
.single
    ld a, b
    ld [wRDirs], a
    ld hl, DirBits
    ld b, 4                     ; arrow codes 4-7
.dir
    ld a, [wRDirs]
    and [hl]
    jr z, .nextDir
    push hl
    push bc
    ld a, [wRHeadD]
    ld c, a
    call AddHeadItem
    pop bc
    pop hl
.nextDir
    inc hl
    inc b
    bit 3, b
    jr z, .dir
    ret

DirBits:                        ; arrow codes 4-7
    db PAD_UP, PAD_DOWN, PAD_LEFT, PAD_RIGHT

; b = draw code (0-11), c = bottom pixel - band (-8..8)
AddHeadItem:
    call NewItem
    ret nc
    ld a, b
    ld [hli], a
    ld [hl], c
    ld a, b
    sub 4
    ret c                       ; button lane: fixed palette
    ld e, a
    ld a, c
    add 7
    cp 15
    ret nc                      ; d = +-8: just the gap row, no color
    ld a, e                     ; * 3
    add a
    add e
    ld e, a
    ld d, 0
    ld hl, HeadTileColor
    add hl, de
    ld de, wRHeadBits
    ld b, 3
.tile
    ld a, [de]
    or [hl]
    ld [de], a
    inc hl
    inc de
    dec b
    jr nz, .tile
    ret

; b = body item code (see BODY_CODE); wRLmin (| phase << 4), wRLmax, wRCap.
; Its color goes to the D-pad tiles it covers (a rail: just its own ones).
AddBodyItem:
    call NewItem
    ret nc
    ld a, b
    ld [hli], a
    ld a, [wRLmin]
    ld [hli], a
    ld a, [wRLmax]
    ld [hli], a
    ld a, [wRCap]
    ld [hl], a
    ld a, b
    and 3
    ld e, a
    ld d, 0
    ld hl, ArrowColor
    add hl, de
    ld c, [hl]
    ld a, b
    ld e, COVER_BODY
    cp BODY_CODE + RAIL_CODES
    jr c, :+
    ld e, %011                  ; left rail: tiles 0-1
    cp BODY_CODE + 2 * RAIL_CODES
    jr c, :+
    ld e, %100                  ; right rail: tile 2
:
    ld a, e
    ld hl, wRBodyBits
    ; fall through
; a = column mask (bit 0-2), c = color bit, hl = wRHeadBits / wRBodyBits
AddColorBits:
    ld b, 3
.loop
    rrca
    jr nc, .skip
    ld e, a
    ld a, [hl]
    or c
    ld [hl], a
    ld a, e
.skip
    inc hl
    dec b
    jr nz, .loop
    ret

; b = button body item code (BTN_BODY_CODE + style * 4 + lane); wRLmin
; (| phase << 4), wRLmax, wRCap. The lane's palette is fixed: just mark the
; lane in wRBtnBodies.
AddBtnBodyItem:
    call NewItem
    ret nc
    ld a, b
    ld [hli], a
    ld a, [wRLmin]
    ld [hli], a
    ld a, [wRLmax]
    ld [hli], a
    ld a, [wRCap]
    ld [hl], a
    ld a, b
    and 3
    ld e, a
    ld d, 0
    ld hl, LaneBits
    add hl, de
    ld a, [wRBtnBodies]
    or [hl]
    ld [wRBtnBodies], a
    ret

LaneBits:
    db 1, 2, 4, 8

; -> hl = new item, carry set; no carry if the list is full
NewItem:
    ld a, [wRItemCount]
    cp MAX_ITEMS
    ret nc
    ld e, a
    inc a
    ld [wRItemCount], a
    ld a, e
    add a
    add a
    ld e, a
    ld d, 0
    ld hl, wRItems
    add hl, de
    scf
    ret

ArrowColor:                     ; directions: 1 amber (up), 2 cyan (down), 4 green (left/right)
    db 1, 2, 4, 4
; Head codes 4-11: color bits of D-pad tiles 0-2: the tiles the shape
; covers (COVER_*), and tile 0 too wherever tile 1 is colored, so a left
; rail (tiles 0-1) next to a head never shows two colors. Left / Right sit
; on their own side; a diagonal arrow takes the Up / Down color (its side
; tells left from right).
HeadTileColor:
    db 1, 1, 1                  ; up
    db 2, 2, 2                  ; down
    db 4, 4, 0                  ; left
    db 0, 0, 4                  ; right
    db 1, 1, 0                  ; up-left
    db 1, 1, 1                  ; up-right
    db 2, 2, 0                  ; down-left
    db 2, 2, 2                  ; down-right
ASSERT COVER_UP == %110 && COVER_DOWN == %110 && COVER_LEFT == %011 && COVER_RIGHT == %100
ASSERT COVER_UPLEFT == %011 && COVER_UPRIGHT == %110 && COVER_DOWNLEFT == %011 && COVER_DOWNRIGHT == %110
BodyPal:
    db PAL_UP, PAL_DOWN, PAL_LR, PAL_LR

; Left / Right long notes are always a narrow rail on their own side; Up /
; Down ones are full width. Where an Up / Down body and a Left / Right rail
; share lines (two long notes at once), the Up / Down one becomes a rail on
; the other side there: add a rail item for each over those lines (drawn
; after, over the full-width body). Each rail has its own D-pad tiles
; (left: tiles 0-1, right: tile 2), which then take its color.
SplitBodies:
    ld a, [wRItemCount]
    cp 2
    ret c
    dec a
    ld [wRD], a                 ; outer: the items with another one after them
    ld hl, wRItems
.outer
    ld a, [wRD]
    ld [wRK], a                 ; inner: the (original) items after item hl
    ld a, [hl]
    call IsBody
    jr nc, .nextOuter
    ld [wRDirs], a
    ld d, h
    ld e, l
.inner
    ld a, e
    add 4
    ld e, a
    jr nc, :+
    inc d
:
    ld a, [de]
    call IsBody
    jr nc, .nextInner
    ld b, a
    ld a, [wRDirs]
    xor b
    and 2                       ; different axes
    call nz, AddRails
.nextInner
    ld a, [wRK]
    dec a
    ld [wRK], a
    jr nz, .inner
.nextOuter
    ld a, l
    add 4
    ld l, a
    jr nc, :+
    inc h
:
    ld a, [wRD]
    dec a
    ld [wRD], a
    jr nz, .outer
    ret

; a = item code -> carry if it is a D-pad hold body, a = its direction
IsBody:
    cp BTN_BODY_CODE
    ret nc                      ; a button body (no carry)
    sub BODY_CODE
    ccf
    ret nc
    and 3
    scf
    ret

; hl, de = two body items of different axes: add a rail item for each over
; the lines both cover. Keeps hl and de.
AddRails:
    push hl
    push de
    inc hl
    inc de
    ld a, [de]
    and 7
    ld b, a
    ld a, [hli]
    and 7
    cp b
    jr nc, :+
    ld a, b
:
    ld [wRLine], a              ; lo = the larger lmin
    inc de
    ld a, [de]
    ld b, a
    ld a, [hl]
    cp b
    jr c, :+
    ld a, b
:
    ld [wRLmax], a              ; hi = the smaller lmax
    pop de
    pop hl
    ld b, a
    ld a, [wRLine]
    cp b
    jr z, .overlap
    ret nc                      ; lo > hi: no line in common
.overlap
    ld a, [hl]                  ; c = side of the horizontal one (L 0, R 1)
    bit 1, a
    jr nz, :+
    ld a, [de]
:
    and 1
    ld c, a
    ld a, [hl]                  ; item hl: horizontal -> its side, else the other
    bit 1, a
    ld a, c
    jr nz, :+
    xor 1
:
    push de
    call AddRail
    pop de
    push hl
    push de
    ld h, d
    ld l, e
    ld a, [hl]                  ; item de: the same
    bit 1, a
    ld a, c
    jr nz, :+
    xor 1
:
    call AddRail
    pop de
    pop hl
    ret

; hl = body item (full width or already a rail), a = side (0 left, 1 right):
; add its rail item over lines wRLine-wRLmax, and give that side's D-pad
; tiles (left: 0-1, right: 2) the item's color. Keeps hl and c.
AddRail:
    push hl
    push bc
    ld c, a
    ld a, [hli]
    ld b, a                     ; code
    ld a, [hli]
    and $F0                     ; phase
    ld e, a
    ld a, [wRLine]
    or e
    ld [wRLmin], a
    inc hl
    ld a, [hl]
    ld [wRCap], a
    ld a, b
:
    cp BODY_CODE + RAIL_CODES   ; back to the full-width code
    jr c, :+
    sub RAIL_CODES
    jr :-
:
    add RAIL_CODES              ; variant 1: left rail
    bit 0, c
    jr z, :+
    add RAIL_CODES              ; variant 2: right rail
:
    ld b, a
    call NewItem                ; (keeps bc)
    jr nc, .color
    ld a, b
    ld [hli], a
    ld a, [wRLmin]
    ld [hli], a
    ld a, [wRLmax]
    ld [hli], a
    ld a, [wRCap]
    ld [hl], a
.color
    ld a, b
    and 3
    ld e, a
    ld d, 0
    ld hl, ArrowColor
    add hl, de
    ld a, [hl]
    ld hl, wRBodyBits + 1       ; D-pad tile 1 (left) or 2 (right)
    ld e, c
    add hl, de
    ld [hl], a
    bit 0, c
    jr nz, :+
    ld [wRBodyBits], a          ; the left rail: tile 0 too
:
    pop bc
    pop hl
    ret

; hl = NOTE_DRAW of a hold just loaded. If a perpendicular hold covers its
; start (start <= frame < end), both directions are held from here: the
; head becomes the diagonal of the two (NOTE_DRAW |= diagonal << 4). A hold that
; starts on the same frame gets the same diagonal.
MarkDiagonalHead:
    ld a, l
    and $F0
    ld [wMarkSlot], a
    ld a, h
    ld [wMarkSlot + 1], a
    ld a, [wMarkSlot]
    or NOTE_COMBO
    ld l, a
    ld a, [hl]
    ld [wMarkDir], a
    ld a, l
    and $F0
    or NOTE_FRAME
    ld l, a
    ld a, [hli]
    ld [wMarkFrame], a
    ld a, [hl]
    ld [wMarkFrame + 1], a
    ld hl, wNotes
.slot
    ld a, [hl]                  ; NOTE_STATE (hl = a slot)
    and a
    jr z, .next
    ld a, l
    or NOTE_TYPE
    ld l, a
    ld a, [hli]
    cp CHART_HOLD
    jr nz, .next
    ld a, [hl]                  ; NOTE_COMBO: its direction
    ld c, a
    and PAD_BUTTONS
    jr nz, .next                ; a button hold
    ld a, [wMarkDir]
    xor c
    and PAD_UP | PAD_DOWN       ; perpendicular (not itself, not the same axis)
    jr z, .next
    ld a, l
    and $F0
    or NOTE_FRAME
    ld l, a
    ld a, [wMarkFrame]          ; new frame - its frame
    sub [hl]
    ld e, a
    inc hl
    ld a, [wMarkFrame + 1]
    sbc [hl]
    jr c, .next                 ; it starts later
    or e
    ld b, a                     ; 0: they start together
    ld a, l
    and $F0
    or NOTE_END
    ld l, a
    ld a, [wMarkFrame]          ; new frame - its end
    sub [hl]
    inc hl
    ld a, [wMarkFrame + 1]
    sbc [hl]
    jr nc, .next                ; it has ended by then
    ld a, [wMarkDir]            ; d = diagonal (8 + down * 2 + right) << 4
    or c
    ld d, $80
    bit PADB_DOWN, a
    jr z, :+
    ld d, $A0
:
    bit PADB_RIGHT, a
    jr z, :+
    ld a, d
    add $10
    ld d, a
:
    push hl
    ld a, [wMarkSlot]           ; the new hold's head
    or NOTE_DRAW
    ld l, a
    ld a, [wMarkSlot + 1]
    ld h, a
    ld a, [hl]
    and $0F
    or d
    ld [hl], a
    pop hl
    ld a, b
    and a
    jr nz, .next
    ld a, l                     ; starting together: its head too
    and $F0
    or NOTE_DRAW
    ld l, a
    ld a, [hl]
    and $0F
    or d
    ld [hl], a
.next
    ld a, l
    and $F0
    add NOTE_SIZE
    ld l, a
    jp nc, .slot
    inc h
    ld a, h
    cp HIGH(wNotes + NOTE_SLOTS * NOTE_SIZE)
    jp nz, .slot
    ret

; a = note state -> a = hold body style: 0 not hit yet, 1 held (bright),
; 2 missed or released (dimmed)
HoldStyle:
    cp ST_MISSED
    jr nc, .dim
    sub ST_PENDING
    ret
.dim
    ld a, 2
    ret
ASSERT ST_HOLDING == ST_PENDING + 1 && ST_HOLD_END > ST_MISSED

; hl = body item (code, lmin | phase << 4, lmax, cap line). Draws lines
; lmin-lmax into D-pad tiles 1-2 (the left rail: tiles 0-1; a button body:
; its lane's 2 tiles): the 3
; cap lines from the cap line down, below them the 8-line repeat, line l
; showing pattern row (phase - l) & 7 (so the chevrons stay put relative to
; the note).
DrawBody:
    ld a, [hli]
    push hl
    cp BTN_BODY_CODE
    jr c, .dpad
    sub BTN_BODY_CODE           ; style * 4 + lane
    ld c, a
    and 3                       ; column offset: (3 + 2 * lane) * 16
    swap a
    add a
    add 3 * 16
    ld [wRColOff], a
    ld a, c
    rrca
    rrca
    and 3
    ld c, a                     ; style
    add a
    ld e, a
    add a
    add a
    add a
    add e                       ; * 18
    ld hl, wBtnHoldCap
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    st_hl_mem wRCapShape
    ld a, c
    add a
    add c
    swap a                      ; * 48
    ld hl, wBtnHoldPattern
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    st_hl_mem wRShape
    jr .shapes
.dpad
    ld c, a
    ld a, 16                    ; D-pad tiles 1-2
    ld [wRColOff], a
    ld a, c
    cp BODY_CODE + RAIL_CODES
    jr c, .colOff
    cp BODY_CODE + 2 * RAIL_CODES
    jr nc, .colOff
    xor a                       ; the left rail: tiles 0-1
    ld [wRColOff], a
    ld a, c
.colOff
    sub BODY_CODE               ; (variant * 3 + style) * 4 + direction
    ld e, a
    and %11111100
    rrca
    rrca                        ; variant * 3 + style
    ld c, a
    add a
    add a
    add a
    add c
    add a                       ; * 18
    ld hl, wHoldCap
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    st_hl_mem wRCapShape
    ld l, e
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl                  ; * 16
    ld d, h
    ld e, l
    add hl, hl
    add hl, de                  ; * 48
    ld de, wHoldPattern
    add hl, de
    st_hl_mem wRShape
.shapes
    pop hl
    ld a, [hli]
    ld b, a
    and 7
    ld [wRLine], a              ; lmin
    ld a, b
    swap a
    and 7
    ld [wRK], a                 ; phase
    ld a, [hli]
    ld [wRLmax], a
    ld a, [hl]
    ld [wRCap], a
    ; de = dest, first tile, line lmin; c = lines to draw
    ld a, [wRLine]
    ld b, a
    add a
    ld e, a
    ld a, [wRColOff]
    add e
    ld e, a
    ld d, 0
    ld_hl_mem wRDest
    add hl, de
    ld d, h
    ld e, l
    ld a, [wRLmax]
    sub b
    inc a
    ld c, a
    ; the cap's lines first: rows lmin - cap .. 2 of the cap
    ld a, [wRCap]
    cp $80
    jr z, .repeat
    ld l, a
    ld a, b
    sub l                       ; first cap row (0-2)
    cp 3
    jr nc, .repeat
    ld l, a
    ld a, 3
    sub l
    ld b, a                     ; cap rows left
    ld a, l
    add a
    add l
    add a                       ; * 6
    ld l, a
    ld a, [wRCapShape]
    add l
    ld l, a
    ld a, [wRCapShape + 1]
    adc 0
    ld h, a
.capLine
    body_line
    dec c
    ret z
    dec b
    jr nz, .capLine
.repeat
    ; below it the 8-line repeat: line l shows row q = (phase - l) & 7,
    ; l = lmax + 1 - (lines left)
    ld a, [wRLmax]
    inc a
    sub c
    ld b, a
    ld a, [wRK]
    sub b
    and 7
    ld b, a                     ; q
    add a
    add b
    add a                       ; * 6
    ld l, a
    ld a, [wRShape]
    add l
    ld l, a
    ld a, [wRShape + 1]
    adc 0
    ld h, a
.repLine
    body_line
    dec c
    ret z
    ld a, b                     ; next line: row q - 1 (row 0 -> row 7)
    and a
    jr z, .wrap
    dec b
    ld a, l
    sub 12
    ld l, a
    jr nc, .repLine
    dec h
    jr .repLine
.wrap
    ld b, 7
    ld a, l
    add 7 * 6 - 6
    ld l, a
    jr nc, .repLine
    inc h
    jr .repLine

; a = d (bottom pixel - band, -8..8) of a D-pad note: clear the hold body
; area (cap width and the rails, D-pad tiles 1-2, and tile 0 when a left
; rail is in this band) on the note's lines (-d .. 7-d) and one more line
; above and below, so the note keeps its whole silhouette.
ClearGap:
    ld c, a
    ld a, [wRBodyBits]          ; a left rail reaches into tile 0
    and a
    jr z, .tiles12
    push bc
    xor a                       ; tiles 0-1 (tile 1 is done below)
    ld [wRColOff], a
    ld a, GAP_KEEP0
    ld [wRKeep1], a
    ld a, $FF
    ld [wRKeep2], a
    ld a, c
    call ClearGapAt
    pop bc
.tiles12
    ld a, 16
    ld [wRColOff], a
    ld a, GAP_KEEP1
    ld [wRKeep1], a
    ld a, GAP_KEEP2
    ld [wRKeep2], a
    ld a, c
    jr ClearGapAt

; a = d of a button note, c = its lane: the same in the lane's 2 tiles.
ClearBtnGap:
    ld b, a
    ld a, c
    swap a
    add a
    add 3 * 16
    ld [wRColOff], a
    ld a, BTN_GAP_KEEP1
    ld [wRKeep1], a
    ld a, BTN_GAP_KEEP2
    ld [wRKeep2], a
    ld a, b
    ; fall through
; a = d; wRColOff = 16 * the first of the two tiles, wRKeep1/2 = their AND masks
ClearGapAt:
    ld c, a
    cpl                         ; -d - 1
    bit 7, a
    jr z, .first
    xor a
.first
    ld b, a                     ; first line
    ld a, 8
    sub c                       ; 8 - d
    cp 8
    jr c, .last
    ld a, 7
.last
    sub b
    ret c
    inc a
    ld c, a                     ; lines
    ld a, b
    add a
    ld e, a
    ld a, [wRColOff]
    add e
    ld e, a
    ld d, 0
    ld_hl_mem wRDest
    add hl, de
.line
    ld a, [wRKeep1]
    ld b, a
    ld a, [hl]
    and b
    ld [hli], a
    ld a, [hl]
    and b
    ld [hl], a
    ld de, 15
    add hl, de                  ; tile 2, same line
    ld a, [wRKeep2]
    ld b, a
    ld a, [hl]
    and b
    ld [hli], a
    ld a, [hl]
    and b
    ld [hl], a
    ld de, -15
    add hl, de                  ; tile 1, next line
    dec c
    jr nz, .line
    ret

; hl = head item (code, d)
DrawHead:
    ld a, [hli]
    ld b, a                     ; code
    ld a, [hl]
    ld [wRD], a
    add 7
    cp 15
    ret nc                      ; d = +-8: only its gap row is in this band
    ld a, b
    cp 4
    jr nc, .arrow
    ; button lane: column 3 + 2 * lane, 2 tiles, 6 bytes per row
    add a
    add 3
    ld [wRCol0], a
    ld a, 2
    ld [wRNCols], a
    ld a, b
    cp 2
    ld hl, ShapePill
    jr c, .shape
    ld hl, ShapeGem
    jr .shape
.arrow
    xor a
    ld [wRCol0], a
    ld a, 3
    ld [wRNCols], a
    ld a, b
    sub 4
    ld e, a
    ld d, 0
    ld hl, ShapeDpadOffsets
    add hl, de
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a
.shape
    ; rows k = max(0, d) .. min(7, 7 + d): 8 - |d| rows, from
    ; hl = shape + k * ncols * 3 into de = dest + col0 * 16 + (k - d) * 2
    ld a, [wRD]
    bit 7, a
    jr z, .kSet
    xor a
.kSet
    ld c, a                     ; first k
    ld a, [wRNCols]
    cp 2
    ld a, c
    jr z, .twoCols
    add a                       ; * 9
    add a
    add a
    add c
    jr .rowOffset
.twoCols
    add a                       ; * 6
    add c
    add a
.rowOffset
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [wRD]
    ld b, 0                     ; b = first dest line * 2
    bit 7, a
    jr z, .rows
    cpl
    inc a                       ; -d
    ld b, a
    add a
    ld c, a
    ld a, b
    ld b, c
.rows
    ld c, a                     ; |d|
    ld a, 8
    sub c
    ld [wRK], a                 ; rows
    ld a, [wRCol0]
    swap a
    add b
    ld b, a
    ld a, [wRDest]
    add b
    ld e, a
    ld a, [wRDest + 1]
    adc 0
    ld d, a
.row
    push de
    ld a, [wRNCols]
    ld c, a
.col
    blit_pair
    ld a, e                     ; next tile, same line (16 - 1 further)
    add 15
    ld e, a
    jr nc, .sameHigh
    inc d
.sameHigh
    dec c
    jr nz, .col
    pop de
    inc e                       ; next line (stays inside the tile)
    inc e
    ld a, [wRK]
    dec a
    ld [wRK], a
    jr nz, .row
    ret

ShapeDpadOffsets:               ; codes 4-11
FOR N, 8
    dw ShapeDpad + N * 72
ENDR

; =============================================================================
; Pause: auto-pause, menu (Continue / Retry / Quit), count-in
; =============================================================================

; After a frame's judging: once a note has been missed with no new press
; since, count frames; pause after AUTO_PAUSE of them (1 s), as soon as at
; least AUTO_PAUSE_MISSES notes have been missed ("stopped playing"). A new
; press resets everything, so one miss followed by a rest (or a long rest
; followed by one miss) does not pause.
TrackIdle:
    ldh a, [hJoyPressed]
    and a
    jr z, .noPress
    xor a
    ld [wIdle], a
    ld [wIdleMiss], a
    ret
.noPress
    ld a, [wIdleMiss]
    and a
    ret z                       ; nothing missed yet: the timer doesn't run
    ld hl, wIdle
    ld a, [hl]
    cp AUTO_PAUSE
    jr nc, .counted             ; (stops at AUTO_PAUSE)
    inc a
    ld [hl], a
.counted
    cp AUTO_PAUSE
    ret c
    ld a, [wIdleMiss]
    cp AUTO_PAUSE_MISSES
    ret c
    ; fall through
; Freeze the song and show the menu over the lanes (7 band rows around the
; middle of the screen, drawn by RenderBand while wPauseState = PAUSE_MENU).
OpenPause:
    xor a
    ld [wPlayDebugPause], a
    ld [wPauseCursor], a
    call AudioPause
    ld a, PAUSE_MENU
    ld [wPauseState], a
    ld hl, wPauses
    inc [hl]
    ld a, 1                     ; dim the lanes
    ld [wPalRequest], a
    ld a, (1 << MENU_ROWS) - 1
    ld [wMenuDirty], a
    ; top row: the band at screen line ~MENU_TOP_LINE (line y shows pixel
    ; P(next) + JUDGE_LINE - y)
    ld_hl_mem wNextP
    ld de, JUDGE_LINE - MENU_TOP_LINE + 4
    add hl, de
    ld a, l
    and $F8
    ld l, a
    st_hl_mem wMenuTop
    ret

DEF MENU_TOP_LINE EQU (JUDGE_LINE + 1 - MENU_ROWS * 8) / 2

; PlayfieldUpdate while paused (a = wPauseState). Nothing is judged.
PauseUpdate:
    cp PAUSE_COUNT
    jr z, .countIn
    ldh a, [hJoyPressed]
    ld b, a
    ld a, [wPauseCursor]
    ld c, a
    bit PADB_A, b
    jr nz, .select
    bit PADB_UP, b
    jr z, .notUp
    dec a
    bit 7, a
    jr z, .move
    ld a, MENU_ITEMS - 1
    jr .move
.notUp
    bit PADB_DOWN, b
    jp z, UpdateTail
    inc a
    cp MENU_ITEMS
    jr c, .move
    xor a
.move
    ld [wPauseCursor], a
    call .itemRows              ; redraw the old and the new item
    ld b, a
    ld a, c
    call .itemRows
    or b
    ld hl, wMenuDirty
    or [hl]
    ld [hl], a
    jp UpdateTail
.itemRows                       ; a = item -> a = its box rows (keeps bc)
    ld e, a
    ld d, 0
    ld hl, GfxMenuItemRows
    add hl, de
    ld a, [hl]
    ret
.select
    ld a, c
    cp MENU_RETRY
    jr z, .retry
    cp MENU_QUIT
    jp z, GoToSongSelect
    ld a, PAUSE_COUNT           ; Continue: remove the menu, count in
    ld [wPauseState], a
    ld a, COUNT_IN
    ld [wCountIn], a
    ld a, (1 << MENU_ROWS) - 1
    ld [wMenuDirty], a
    jp UpdateTail
.retry
    ld a, [wCurrentSong]
    jp GoToPlay
.countIn
    ld hl, wCountIn
    dec [hl]
    jp nz, UpdateTail
    xor a
    ld [wPauseState], a
    ld [wIdle], a
    ld [wIdleMiss], a
    ld a, 2                     ; lanes back to full brightness
    ld [wPalRequest], a
    call AudioResume
    jp UpdateTail

; Queue the menu rows marked in wMenuDirty (bit k = k-th row from the top).
ScheduleMenuBands:
.loop
    ld a, [wVBBandCount]
    cp 2
    ret nc
    ld a, [wMenuDirty]
    and a
    ret z
    ld b, 1
    ld c, 0
.find
    rrca
    jr c, .found
    sla b
    inc c
    jr .find
.found
    ld a, [wMenuDirty]
    xor b
    ld [wMenuDirty], a
    ld a, c                     ; band = wMenuTop - 8k
    add a
    add a
    add a
    ld e, a
    ld a, [wMenuTop]
    sub e
    ld l, a
    ld a, [wMenuTop + 1]
    sbc 0
    ld h, a
    call RenderBandToSlot
    jr .loop

; a = menu row (0 = top). Draws it into [wRDest]: GfxMenuBits in the line's
; color, white side borders, the yellow cursor next to the selected item.
RenderMenuRow:
    ld l, a
    add a
    add a
    add a
    ld [wRLine], a              ; box line of the band's first tile line
    ld h, 0                     ; source = GfxMenuBits + row * 88
    add hl, hl
    add hl, hl
    add hl, hl
    ld d, h
    ld e, l
    add hl, hl
    ld b, h
    ld c, l
    add hl, hl
    add hl, hl
    add hl, bc
    add hl, de
    ld de, GfxMenuBits
    add hl, de
    st_hl_mem wRShape
    ld hl, wRPal
    ld b, LANE_COLS
    ld a, PAL_PANEL
    call MemFill
    ld a, [wPauseCursor]        ; first line of the selected item
    ld b, a
    inc b
    ld a, MENU_ITEM_Y - MENU_ITEM_STEP
.itemY
    add MENU_ITEM_STEP
    dec b
    jr nz, .itemY
    ld [wRCap], a
    xor a
    ld [wRK], a                 ; tile line 0-7
.line
    ; color of this line
    ld a, [wRLine]
    ld e, a
    ld d, 0
    ld hl, GfxMenuLineColor
    add hl, de
    ld a, [hl]
    bit 7, a
    jr z, .color
    and 3
    ld b, a
    ld a, [wPauseCursor]
    cp b
    ld a, 2                     ; selected item: white
    jr z, .color
    dec a                       ; others: lavender
.color
    ld [wRCol], a
    ; hl = dest line, de = source line
    ld a, [wRK]
    add a
    ld e, a
    ld d, 0
    ld_hl_mem wRDest
    add hl, de
    push hl
    ld_hl_mem wRShape
    ld d, h
    ld e, l
    pop hl
    ld c, LANE_COLS
.col
    ld a, [de]
    inc de
    ld b, a
    ld a, [wRCol]
    rrca
    ld a, b
    jr c, .p0
    xor a
.p0
    ld [hli], a
    ld a, [wRCol]
    and 2
    ld a, b
    jr nz, .p1
    xor a
.p1
    ld [hl], a
    ld a, l
    add 15
    ld l, a
    adc h
    sub l
    ld h, a
    dec c
    jr nz, .col
    ld a, e
    ld [wRShape], a
    ld a, d
    ld [wRShape + 1], a
    ; side borders (color 2) and the cursor (color 3)
    ld a, [wRK]
    add a
    ld e, a
    ld d, 0
    ld_hl_mem wRDest
    add hl, de
    res 7, [hl]
    inc hl
    set 7, [hl]
    dec hl
    push hl
    ld de, (LANE_COLS - 1) * 16
    add hl, de
    res 0, [hl]
    inc hl
    set 0, [hl]
    pop hl
    ld a, [wRCap]
    ld b, a
    ld a, [wRLine]
    sub b
    cp 7
    jr nc, .nextLine
    add a
    ld e, a
    ld d, 0
    push hl
    ld hl, GfxMenuCursor
    add hl, de
    ld a, [hli]
    ld b, a
    ld c, [hl]
    pop hl
    ld a, [hl]                  ; tile 0
    or b
    ld [hli], a
    ld a, [hl]
    or b
    ld [hl], a
    ld de, 15
    add hl, de
    ld a, [hl]                  ; tile 1
    or c
    ld [hli], a
    ld a, [hl]
    or c
    ld [hl], a
.nextLine
    ld hl, wRLine
    inc [hl]
    ld hl, wRK
    inc [hl]
    ld a, [hl]
    cp 8
    jp nz, .line
    ret

; =============================================================================
; HUD (panel + input icons) and key beams
; =============================================================================

; Key beams: 2 sprites per lit lane right above the judgment line, in the
; playfield's OAM slots (see the header). Every frame, also while paused
; (then no lane lights). The sprites are only rewritten when a glow level
; changed (the shadow OAM keeps them otherwise). About 2 scanlines at most.
UpdateBeams:
    ld c, 0                     ; held lanes (none while paused)
    ld a, [wPauseState]
    and a
    jr nz, .paused              ; paused: the lanes are dimmed, no beams
    ldh a, [hJoyHeld]
    ld c, a
.paused
    ld hl, wBeamGlow
    ld de, BeamLaneMask
    ld b, 5
    xor a
    ld [wBeamChanged], a
.glow
    ld a, [wPauseState]
    and a
    jr nz, .off
    ld a, [de]
    and c
    ld a, BEAM_FADE             ; held: full
    jr nz, .setGlow
    ld a, [hl]                  ; released: fade out
    and a
    jr z, .setGlow
    dec a
    jr .setGlow
.off
    xor a
.setGlow
    cp [hl]
    jr z, .same
    ld [hl], a
    ld a, 1
    ld [wBeamChanged], a
.same
    ; palette: yellow while the lane's last press was a Great
    push hl
    ld a, l                     ; hl = this lane's wBeamPal entry
    add wBeamPal - wBeamGlow
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [wBeamGreat]
    push bc
    ld b, a
    ld a, [de]
    and b
    pop bc                      ; (keeps the flags)
    ld a, BEAM_ATTR | OBJPAL_BEAM
    jr z, .pal
    ld a, BEAM_ATTR | OBJPAL_BEAM_GREAT
.pal
    cp [hl]
    jr z, .samePal
    ld [hl], a
    ld a, 1
    ld [wBeamChanged], a
.samePal
    pop hl
    inc de
    inc hl
    dec b
    jr nz, .glow
    ld a, [wBeamChanged]
    and a
    ret z
.draw
    ld hl, wShadowOAM + OAM_PLAY_FIRST * 4
    ld de, wBeamGlow
    ld bc, 0                    ; b = lane, c = beams drawn
.lane
    ld a, [de]                  ; level = glow / 2: 3 held, 2, 1, then off
    srl a
    jr z, .nextLane
    push de
    add T_BEAM - 1
    push hl
    ld hl, wBeamPal - wBeamGlow
    add hl, de
    ld e, [hl]                  ; attributes: the lane's palette
    pop hl
    ld d, a
    ld a, b
    and a
    ld a, 6 + 8                 ; OAM X of the D-pad lane (x 6-21)
    jr z, .x
    ld a, b                     ; button lanes: x = 16 * lane + 8
    swap a
    add 8 + 8
.x
    ld [hl], BEAM_Y
    inc l
    ld [hli], a
    ld [hl], d
    inc l
    ld [hl], e
    inc l
    ld [hl], BEAM_Y
    inc l
    add 8
    ld [hli], a
    ld [hl], d
    inc l
    ld [hl], e
    inc l
    pop de
    inc c
    ld a, c
    cp BEAM_LANES
    jr z, .hide                 ; slots full: a 5th lane gets no beam
.nextLane
    inc de
    inc b
    ld a, b
    cp 5
    jr nz, .lane
.hide                           ; the remaining slots: off screen
    ld a, l
    cp LOW(wShadowOAM + (OAM_PLAY_FIRST + OAM_PLAY_COUNT) * 4)
    ret z
    ld [hl], 0
    inc l
    inc l
    inc l
    inc l
    jr .hide
    ASSERT (OAM_PLAY_FIRST + OAM_PLAY_COUNT) * 4 <= 256, "shadow OAM is page aligned"

; Input of each beam lane: D-pad (any direction), SELECT, START, B, A.
BeamLaneMask:
    db PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT, PAD_SELECT, PAD_START, PAD_B, PAD_A

; Rebuild the changed HUD parts into buffers; HudFlush writes them to VRAM.
HudBuild:
    call BuildCountRow          ; one judgment counter row per frame
    jr z, .noCount
    ld hl, wHudFlush
    set 4, [hl]
.noCount
    ld a, [wHudChanged]
    and a
    ret z
    ld b, a
    ld a, [wHudFlush]
    or b
    ld [wHudFlush], a
    xor a
    ld [wHudChanged], a

    bit 0, b
    jr z, .noScore
    push bc
    ld hl, wScore + 3
    ld de, wHudScore
    ld a, [hld]
    call .digit
    ld c, 3
.scoreByte
    ld a, [hl]
    swap a
    call .digit
    ld a, [hld]
    call .digit
    dec c
    jr nz, .scoreByte
    pop bc
.noScore

    bit 1, b
    jr z, .noCombo
    push bc
    call BuildCombo
    pop bc
.noCombo

    bit 2, b
    jr z, .noJudge
    push bc
    ld a, [wJudgeTimer]
    and a
    jr z, .judgeNone
    ld a, [wLastJudgment]
.judgeNone
    ld c, a
    ld e, a
    ld d, 0
    ld hl, GfxJudgeAttrs
    add hl, de
    ld a, [hl]
    ld [wHudJudgeA], a
    ld a, c
    add a
    add c
    add a                       ; * 6
    ld e, a
    ld hl, GfxJudgeTiles
    add hl, de
    ld de, wHudJudgeT
    ld bc, PANEL_WORD_TILES
    call MemCopy
    pop bc
.noJudge

    bit 3, b
    ret z
    ; input icons (strip rows 1-2): idle or held tiles per lane
    ldh a, [hJoyHeld]
    ld [wIconKey], a
    ld c, a
    swap a                      ; D-pad: 6 tiles per held state (R, L, U, D)
    and $0F
    ld e, a
    add a
    add e
    add a
    ld e, a
    ld d, 0
    ld hl, GfxIconDpad
    add hl, de
    ld de, wHudIcons
    call .three
    ld de, wHudIcons + LANE_COLS
    call .three
    ld de, wHudIcons + 3        ; lanes SEL, STA, B, A
    ld b, PAD_SELECT
    ld hl, GfxIconBtn
    call .lane
    ld b, PAD_START
    ld hl, GfxIconBtn + 8
    call .lane
    ld b, PAD_B
    ld hl, GfxIconBtn + 16
    call .lane
    ld b, PAD_A
    ld hl, GfxIconBtn + 24
    ; fall through
; b = the lane's button, hl = its idle tiles, de = its row 1 destination
; -> de = the next lane's (keeps c)
.lane
    ld a, c
    and b
    jr z, .idle
    ld a, l                     ; held tiles follow the idle ones
    add 4
    ld l, a
    adc h
    sub l
    ld h, a
.idle
    ld a, [hli]
    ld [de], a
    inc de
    ld a, [hli]
    ld [de], a
    push de
    ld a, e                     ; row 2: LANE_COLS - 1 further on
    add LANE_COLS - 1
    ld e, a
    adc d
    sub e
    ld d, a
    ld a, [hli]
    ld [de], a
    inc de
    ld a, [hl]
    ld [de], a
    pop de
    inc de
    ret
.three
    REPT 3
        ld a, [hli]
        ld [de], a
        inc de
    ENDR
    ret

; a = digit (low nibble) -> tile at [de++]
.digit
    push hl
    and $0F
    ld hl, GfxScoreDigits
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl]
    ld [de], a
    inc de
    pop hl
    ret

; Judgment counters (window rows 13-16: Great, Good, Bad, Miss; the words
; are in the panel map). Runs in UpdateTail, so a judgment's own path (sound,
; score) costs nothing more. The first count that differs from wCountShown
; -> its 3 digit tiles in wHudCountT (up to 999, leading zeros blank), its
; map address in wHudCountDst, wCountShown updated, nz. z: all shown.
BuildCountRow:
    ld hl, wJudgeCounts
    ld de, wCountShown
    ld c, 4
.find
    ld a, [de]
    cp [hl]
    jr nz, .found
    inc de
    inc hl
    ld a, [de]
    cp [hl]
    jr nz, .foundHi
    inc de
    inc hl
    dec c
    jr nz, .find
    ret                         ; z
.foundHi
    dec de
    dec hl
.found
    ld a, [hli]                 ; wCountShown = the count
    ld [de], a
    inc de
    push af
    ld a, [hl]
    ld [de], a
    ld h, a
    pop af
    ld l, a
    push hl                     ; the count
    ld a, 4                     ; row 4 - c
    sub c
    ld hl, MAP1 + PANEL_COUNT_ROW * 32 + PANEL_COUNT_COL
    ld de, 32
.row
    jr z, .rowFound
    add hl, de
    dec a
    jr .row
.rowFound
    st_hl_mem wHudCountDst
    pop hl
    ld de, -1000
    add hl, de
    jr c, .max                  ; >= 1000
    ld de, 1000
    add hl, de
    ld b, 0                     ; hundreds
    ld de, -100
.hundreds
    add hl, de
    jr nc, .hundredsDone
    inc b
    jr .hundreds
.hundredsDone
    ld de, 100
    add hl, de                  ; l = 0-99
    ld a, l
    ld c, 0                     ; tens
.tens
    sub 10
    jr c, .tensDone
    inc c
    jr .tens
.tensDone
    add 10                      ; a = ones
    jr .digits
.max
    ld b, 9
    ld c, 9
    ld a, 9
.digits
    ld e, a                     ; e = ones
    ld hl, wHudCountT
    ld d, b                     ; d: a digit has been shown (the hundreds)
    ld a, b
    call .lead
    ld a, c
    or d
    ld d, a
    ld a, c
    call .lead
    ld a, e
    call .tile
    ld [hl], a
    or 1                        ; nz
    ret
; a = digit -> its tile at [hl++], or a blank while d = 0 (no digit shown
; yet, this one 0 too)
.lead
    inc d
    dec d
    jr nz, .show
    ld a, T_BLANK0
    ld [hli], a
    ret
.show
    call .tile
    ld [hli], a
    ret
; a = digit -> a = its score digit tile. Keeps hl, bc, de.
.tile
    push hl
    ld hl, GfxScoreDigits
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl]
    pop hl
    ret

; LCD off: wCountShown = $FFFF each, then write every judgment counter row.
AllCountRows:
    ld hl, wCountShown
    ld b, 4 * 2
    ld a, $FF
    call MemFill
.row
    call BuildCountRow
    ret z
    ld a, %10000                ; HudFlush: only the counter row
    ld [wHudFlush], a
    call HudFlush
    jr .row

; Combo label + big digits (rows 10-11, window columns 1-8).
BuildCombo:
    ld a, [wCombo]
    ld b, a
    ld a, [wCombo + 1]
    or b
    jr nz, .show
    ld hl, wHudLabel
    ld b, PANEL_WORD_TILES
    ld a, T_BLANK0
    call MemFill
    ld hl, wHudCombo
    ld b, 16
    ld a, T_BLANK0
    jp MemFill
.show
    ld hl, GfxComboLabel
    ld de, wHudLabel
    ld bc, PANEL_WORD_TILES
    call MemCopy
    ld hl, wHudCombo
    ld b, 16
    ld a, T_BLANK0
    call MemFill
    ; digits, most significant first; n = significant digits
    ld a, [wComboBCD + 1]
    ld b, a
    ld a, [wComboBCD]
    ld c, a
    ld d, 4
    ld a, b
    and $F0
    jr nz, .count
    dec d
    ld a, b
    and a
    jr nz, .count
    dec d
    ld a, c
    and $F0
    jr nz, .count
    dec d
.count
    ; first column = 5 - n (index 4 - n; row 10 at wHudCombo, row 11 at +8)
    ld a, 4
    sub d
    ld e, a
    ld a, d
    ld [wRK], a                 ; digits left
    ld hl, wHudCombo
    ld a, l
    add e
    ld l, a
    adc h
    sub l
    ld h, a
    ; digit stream: b hi, b lo, c hi, c lo; skip the leading 4 - n
    ld a, 4
    sub d
    ld d, a
.skipLead
    ld a, d
    and a
    jr z, .emit
    call .shiftDigits
    dec d
    jr .skipLead
.emit
    ld a, b
    swap a
    and $0F
    push bc
    push hl
    add a
    add a
    ld e, a
    ld d, 0
    ld hl, GfxBigDigits
    add hl, de
    ld d, h
    ld e, l
    pop hl
    ld a, [de]
    ld [hli], a
    inc de
    ld a, [de]
    ld [hl], a
    inc de
    push hl
    ld bc, 7
    add hl, bc
    ld a, [de]
    ld [hli], a
    inc de
    ld a, [de]
    ld [hl], a
    pop hl
    inc hl
    pop bc
    call .shiftDigits
    ld a, [wRK]
    dec a
    ld [wRK], a
    jr nz, .emit
    ret
.shiftDigits                    ; bc <<= 4
    REPT 4
        sla c
        rl b
    ENDR
    ret

; Write the HUD buffers marked in wHudFlush to VRAM (VBlank or LCD off).
HudFlush:
    ld a, [wHudFlush]
    and a
    ret z
    ld b, a
    xor a
    ld [wHudFlush], a
    ldh [rVBK], a

    bit 4, b
    jr z, .noCount
    ld_hl_mem wHudCountDst      ; a counter row: 3 digit tiles
    ld a, [wHudCountT]
    ld [hli], a
    ld a, [wHudCountT + 1]
    ld [hli], a
    ld a, [wHudCountT + 2]
    ld [hl], a
    ASSERT PANEL_COUNT_DIGITS == 3
.noCount

    bit 0, b
    jr z, .noScore
    ld hl, wHudScore
    ld de, MAP1 + PANEL_SCORE_ROW * 32 + 1
    ld c, 7
    call .copy
.noScore
    bit 1, b
    jr z, .noCombo
    ld hl, wHudLabel
    ld de, MAP1 + PANEL_LABEL_ROW * 32 + PANEL_WORD_COL
    ld c, PANEL_WORD_TILES
    call .copy
    ld de, MAP1 + PANEL_COMBO_ROW * 32 + 1
    ld c, 8
    call .copy
    ld de, MAP1 + (PANEL_COMBO_ROW + 1) * 32 + 1
    ld c, 8
    call .copy
.noCombo
    bit 2, b
    jr z, .noJudge
    ld hl, wHudJudgeT
    ld de, MAP1 + PANEL_JUDGE_ROW * 32 + PANEL_WORD_COL
    ld c, PANEL_WORD_TILES
    call .copy
    ld a, 1
    ldh [rVBK], a
    ld a, [wHudJudgeA]
    ld hl, MAP1 + PANEL_JUDGE_ROW * 32 + PANEL_WORD_COL
    REPT PANEL_WORD_TILES
        ld [hli], a
    ENDR
    xor a
    ldh [rVBK], a
.noJudge
    bit 3, b
    ret z
    ld hl, wHudIcons            ; input icons: 2 rows (attributes never change)
    ld de, MAP1 + (STRIP_ROW + 1) * 32 + STRIP_COL
    ld c, LANE_COLS
    call .copy
    ld de, MAP1 + (STRIP_ROW + 2) * 32 + STRIP_COL
    ld c, LANE_COLS
    ASSERT STRIP_ROWS == 3
    ; fall through
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    ret

; =============================================================================
; RAM
; =============================================================================
SECTION "Playfield notes", WRAM0, ALIGN[8]
wNotes: ds NOTE_SLOTS * NOTE_SIZE
wKsQ:   ds KSQ_MAX * KSQ_SIZE   ; queued keysound scans (page aligned)
wKsQCount: db

SECTION "Playfield slot bands", WRAM0, ALIGN[8]
wSlotBands: ds NOTE_SLOTS * 2   ; per slot: lo, count (SetSlotBands)

SECTION "Playfield stage", WRAM0, ALIGN[4]
wStage: ds BAND_BYTES * 2       ; two bands, uploaded by general DMA

SECTION "Playfield WRAM", WRAM0
; exported for tests
wScore::            ds 4        ; 8-digit BCD, little-endian
wCombo::            dw          ; binary
wLastJudgment::     db          ; JUDGE_* (1 Great, 2 Good, 3 Bad, 4 Miss)
wLastHitOffset::    db          ; signed: now - note frame of the last hit
wLastSoundRequest:: db          ; last ID passed to AudioPlaySound
wSoundRequests::    db          ; AudioPlaySound calls since the song started
wJudgeCounts::      ds 4 * 2    ; dw each: Great, Good, Bad, Miss
wHoldsCompleted::   dw
wMaxCombo::         dw          ; binary, best combo of the song
wPlayDebugPause::   db          ; test hook: nonzero opens the pause menu
wPauseState::       db          ; PAUSE_NONE / PAUSE_MENU / PAUSE_COUNT
wPauseCursor::      db          ; 0 Continue, 1 Retry, 2 Quit
wPauses::           db          ; times the menu opened this song
wKeysounds::        ds KS_ENTRIES
wNextBandP::        dw          ; next band to draw (pixel)

wComboBCD:      dw
wSongLength:    dw              ; frames (+ a positive offset); the song ends there
wIdle:          db              ; frames since the first miss after the last press
wIdleMiss:      db              ; notes missed since then (up to AUTO_PAUSE_MISSES)
wHoldKeys:      db              ; TrackHolds: keys of holds being held
wFindMask:      db              ; FindNoteMasked: combo bits that must match
wCountIn:       db
wMenuTop:       dw              ; band of the menu's top row
wMenuDirty:     db              ; menu rows to draw (bit 0 = top row)
wPalRequest:    db              ; VBlank: 1 dim the lanes, 2 restore
wKsAwait:       ds KS_ENTRIES   ; 1: entry waits for its next note to be loaded
wSongActive:    db
wSlotEnd:       dw              ; just past the highest slot in use
wLastUsed:      dw
wNow:           dw              ; wSongFrame - wOffset this frame (signed)
wOffset:        dw              ; offset setting, sign-extended
wSpeed:         dw              ; scroll speed, 8.8 px/frame
wBeatNum:       ds 4            ; right after wSpeed (ReadSettings)
wNowP:          dw              ; P(now)
wNextP:         dw              ; P(now + 1)
wLoadPtr:       dw
wLoadP:         dw
wLoadPending:   db
wLoadDone:      db
wKsPtr:         dw
wKsDone:        db
wBeatOn:        db
wBpm:           dw              ; (SetTempo)
wTempo:         ds 4            ; frames per 8th, 16.16; 0 = by wBpm
wBeatPos:       ds 4            ; 16.16 pixel of the next beat line
wEighthStep:    ds 4            ; 16.16 pixels per 8th
wBeatBar:       db              ; BAR_LINE if the next line starts a bar, else 0
wMeterPtr:      dw              ; the 8ths from the next line to the one after it
wMeterBar:      dw              ; the bar pattern's first
wMeterBars:     db              ; bars left in this meter, 0 = no end
wMeterPickup:   db              ; 8ths from beat 0 to the first bar line
wDivN:          ds 4
wRowBeat:       ds 32           ; beat line (tile line, + BAR_LINE, or $FF) per map row
wDirtyCount:    db
wDirtyList:     ds DIRTY_MAX * 2
wDirtyTmpCount: db
wDirtyTmp:      ds DIRTY_MAX * 2
wJudgeTimer:    db
wPressDirs:     db              ; newly pressed D-pad directions (PressDpad)
wPressCombo:    db
wPressKs:       db
wBestSlot:      dw
wBestD:         db
wScanKs:        db

; render scratch
wRP:            dw
wRRow:          db
wRDest:         dw
wRBeat:         db
wRState:        db
wRItemCount:    db
wRItems:        ds MAX_ITEMS * 4
wRHeadBits:     ds 3            ; color bits of the arrows per D-pad tile
wRBodyBits:     ds 3            ; ... of the hold bodies (right after wRHeadBits)
wRBtnBodies:    db              ; button lanes with a hold body (bit = lane; right after)
wRColOff:       db              ; DrawBody / ClearGapAt: 16 * the first tile column
wRKeep1:        db              ; ClearGapAt: AND masks of the two tiles
wRKeep2:        db
wRPal:          ds LANE_COLS
wRBodyPal:      db
wRHeadD:        db
wRDirs:         db
wRFrame:        dw
wRCol:          db
wRLmin:         db
wRLmax:         db
wRCap:          db
wRLine:         db
wRD:            db
wRK:            db
wRCol0:         db
wRNCols:        db
wRShape:        dw
wRCapShape:     dw
wMarkSlot:      dw              ; MarkDiagonalHead: the new hold's slot,
wMarkDir:       db              ; ... its direction
wMarkFrame:     dw              ; ... and its start frame
wSweepOn:       db              ; a hold's bands are being drawn again
wSweepP:        dw              ; next band of the sweep
wSweepEnd:      dw              ; its last band
wHoldStyle:     ds NOTE_SLOTS   ; per slot: style its hold body was drawn with
wStyleCheck:    db              ; a note changed state: compare the styles

; VBlank work
wVBReady:       db
wVBBandCount:   db
wVBBands:       ds VB_BAND_SIZE * 2
wHudChanged:    db
wHudFlush:      db
wHudScore:      ds 7
wHudLabel:      ds PANEL_WORD_TILES
wHudCombo:      ds 16
wHudJudgeT:     ds PANEL_WORD_TILES
wHudJudgeA:     db
wHudCountT:     ds PANEL_COUNT_DIGITS
wHudCountDst:   dw              ; map address of the counter row in wHudCountT
wCountShown:    ds 4 * 2        ; wJudgeCounts the counter rows show ($FFFF: redraw)
wHudIcons:      ds 2 * LANE_COLS ; strip rows 1 and 2
wIconKey:       db              ; hJoyHeld the icons show
wBeamChanged:   db              ; UpdateBeams: a glow level changed
wBeamGlow:      ds 5            ; per lane (D-pad, SEL, STA, B, A): BEAM_FADE while
                                ; held, then counts down to 0
wBeamPal:       ds 5            ; per lane: its beam sprites' attributes (right after)
wBeamGreat::    db              ; keys (PAD_*, the D-pad as all 4 directions) whose
                                ; lane's last press was a Great: a yellow beam

SECTION "Playfield hold tables", WRAMX
; hold bodies, copied from GfxHoldTables by PlayfieldInit (see DrawBody)
wHoldPattern:   ds HOLD_PATTERN_BYTES
wHoldCap:       ds HOLD_CAP_BYTES
wBtnHoldPattern: ds HOLD_BTN_PATTERN_BYTES
wBtnHoldCap:    ds HOLD_BTN_CAP_BYTES

SECTION "Playfield HRAM", HRAM
hJoyHeld::      db
hJoyPressed::   db
hScy:           db
