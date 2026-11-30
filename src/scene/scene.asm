; Scene: the animation box in the play screen's right panel.
; API: docs/engine-contract.md ("Scene API"); script API: src/scene/scene.inc.
;
; What is where
; -------------
; * Background (window map $9C00 rows 2-8, columns 0-8, BG palette 4, VRAM
;   bank 1 tiles from 216): the frame, a dithered night sky, the moon and a
;   skyline. Every WINDOW_BEATS beats the skyline's body cells get other X/Y
;   flips, so other windows are lit (attribute writes in SceneVBlank).
; * Sprites (OAM slots 0-21 + stars): the emote bubble (2), the mascot (4,
;   right half = left half X-flipped), the equalizer (8 bars, a lower and an
;   upper sprite each) and the stars. Per scanline at most 10 of them: the
;   bubble, the mascot's top row and its bottom row are stacked 8-line bands
;   (one of them per line) next to at most 8 equalizer sprites.
; * Graphics come from gfx/scene/make_scene_gfx.py (src/scene/scene_gfx.*).
;
; Time
; ----
; Everything follows the song clock wSongFrame. The music starts at song
; frame `lead` (SONGHDR_LEAD, the lead-in). The beat position is
; wScenePhase = (frame - lead + 1/2) * BPM / (60 * 59.7275) (the exact BPM, if
; the song has song_tempo) as an 8.24 fixed-point number (beat count mod 256 .
; fraction; negative during the lead-in), advanced by wSceneStep per frame, so
; beat B starts at frame lead + round(B * frames per beat), like scene_wait_beat.
; The mascot is on the ground at each beat and highest half-way between beats.
;
; Script interpreter
; ------------------
; wScenePtr points at the next command (0 = no script or ended). SceneUpdate
; runs commands until a wait that is not due yet (the pointer stays on it),
; scene_end, or SCRIPT_BUDGET commands (a loop without a wait can't hang the
; game; it continues next frame). scene_asm jumps to the code after it;
; that code jumps to SceneResume with hl = where the script continues, which
; re-enters the interpreter loop (the stack is unchanged in between).
; A wait for frame F waits until wSongFrame >= wSceneBase + F; wSceneBase is
; the lead (where the music starts) unless a script calls SceneBaseAtBeat
; (for loops).

INCLUDE "hardware.inc"
INCLUDE "core.inc"
INCLUDE "song.inc"
INCLUDE "src/scene/scene.inc"

DEF SCRIPT_BUDGET EQU 32        ; script commands per frame at most
DEF WINDOW_BEATS  EQU 4         ; skyline windows change every N beats (power of 2)
DEF EMOTE_COUNT   EQU 3
DEF ARMS_FRAMES   EQU 9         ; arms up after a hit (0.15 s)
DEF BLINK_PERIOD  EQU 185       ; the mascot blinks every ~3.1 s ...
DEF BLINK_FRAMES  EQU 7         ; ... for this many frames
DEF EQ_DECAY      EQU 3         ; equalizer heights are in 1/8 px; 0.4 px per frame
DEF EQ_BEAT       EQU 24        ; every beat: at least 3-7 px
DEF EQ_PRESS      EQU 96        ; button press: its lane's bars 12-16 / 10-14 px
DEF EQ_PRESS2     EQU 80
DEF EQ_NOTE       EQU 40        ; music note trigger: 5-9 / 4-8 px
DEF EQ_NOTE2      EQU 32
DEF MAX_BPM       EQU 447       ; BPM * 37453 must fit in 24 bits
DEF STAR_HIDDEN   EQU 36        ; star twinkle cycle (128 frames): hidden 0-35,
DEF STAR_SPARKLE  EQU 96        ; plus shape 96-111 (stars that sparkle)
DEF STAR_SPARKLE_END EQU 112

DEF BCPSF_INC     EQU %10000000 ; BCPS / OCPS auto-increment
DEF OAMF_XFLIP    EQU %00100000
DEF OAM_YOFS      EQU 16
DEF OAM_XOFS      EQU 8

; OAM slots
RSSET OAM_SCENE_FIRST
DEF SLOT_BUBBLE   RB 2
DEF SLOT_MASCOT   RB 4          ; top left, top right, bottom left, bottom right
DEF SLOT_EQ_LOW   RB 8
DEF SLOT_EQ_HIGH  RB 8
DEF SLOT_STARS    RB NUM_STARS
DEF SLOT_END      RB 0
ASSERT SLOT_END <= OAM_SCENE_FIRST + OAM_SCENE_COUNT
ASSERT SLOT_EQ_HIGH == SLOT_EQ_LOW + 8

; Song start code that doesn't read the song bank (ROM0 is full). farcall it.
SECTION "Scene start", ROMX

; wSceneStep from the song's BPM (wSceneBpm), unless the exact tempo is there
; already: wSceneStep = BPM * 2^24 * 100 / 358365 ~= BPM * 37453 / 8 (beats per
; frame, 24-bit fraction). wScenePhase = -step / 2 (half a frame early, so a
; beat starts on the frame nearest to it), back by the lead-in.
SceneTempo:
    ld hl, wSceneStep
    ld a, [hli]
    or [hl]
    inc hl
    or [hl]
    jr nz, .stepSet
    ld hl, wSceneBpm
    ld a, [hli]
    ld c, a
    ld b, [hl]
    ld a, b
    or c
    jr nz, .bpmSet
    ld c, 120                   ; no tempo: 120 BPM
.bpmSet
    ld a, b                     ; clamp to MAX_BPM
    cp HIGH(MAX_BPM)
    jr c, .bpmOk
    jr nz, .clamp
    ld a, c
    cp LOW(MAX_BPM) + 1
    jr c, .bpmOk
.clamp
    ld bc, MAX_BPM
.bpmOk
    ld hl, 0                    ; e:hl = bc * 37453
    ld e, l
    ld a, 16
.mul
    add hl, hl
    rl e
    sla c
    rl b
    jr nc, .noAdd
    push bc
    ld bc, 37453
    add hl, bc
    pop bc
    jr nc, .noAdd
    inc e
.noAdd
    dec a
    jr nz, .mul
    REPT 3                      ; / 8
    srl e
    rr h
    rr l
    ENDR
    ld a, l
    ld [wSceneStep], a
    ld a, h
    ld [wSceneStep + 1], a
    ld a, e
    ld [wSceneStep + 2], a
.stepSet
    ld hl, wSceneStep
    ld a, [hli]
    ld b, [hl]
    inc hl
    ld e, [hl]
    ld h, b
    ld l, a
    srl e                       ; phase = 0 - step / 2
    rr h
    rr l
    xor a
    sub l
    ld [wScenePhase], a
    ld a, 0
    sbc h
    ld [wScenePhase + 1], a
    ld a, 0
    sbc e
    ld [wScenePhase + 2], a
    ld a, 0
    sbc 0
    ld [wScenePhase + 3], a
    ; fall through

; Move the beat phase back by the lead-in (wSceneLead, from SONGHDR_LEAD):
; phase -= lead * step, so beat 0 starts at song frame `lead`
; and the mascot bounces in time during the lead-in too.
LeadPhase:
    ld a, [wSceneLead]
    and a
    ret z
    ld b, a
.frame
    ld hl, wScenePhase
    ld de, wSceneStep
    ld a, [de]
    ld c, a
    ld a, [hl]
    sub c
    ld [hli], a
    inc de
    ld a, [de]
    ld c, a
    ld a, [hl]
    sbc c
    ld [hli], a
    inc de
    ld a, [de]
    ld c, a
    ld a, [hl]
    sbc c
    ld [hli], a
    ld a, [hl]
    sbc 0
    ld [hl], a
    dec b
    jr nz, .frame
    ret

SECTION "Scene", ROM0

; =============================================================================
; SceneInit: LCD off, hl = song header (song bank mapped). The built-in
; tiles, palettes and box, then the song's scene definition (if any), then
; its init hook.
; =============================================================================
SceneInit::
    push hl
    ldh a, [hCurROMBank]        ; the song's bank: mapped again below
    ld [wSceneBank], a
    ld a, BANK(SceneTiles)
    rombank
    ld a, 1
    ldh [rVBK], a
    ld hl, SceneTiles
    ld de, $8000 + SCENE_FIRST_TILE * 16
    ld bc, SceneTilesEnd - SceneTiles
.tiles
    ld a, [hli]
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, .tiles
    ld hl, SceneBoxAttr         ; attributes in bank 1
    ld de, 0
    call CopyBoxMap
    xor a
    ldh [rVBK], a
    ld hl, SceneBoxMap
    ld de, 0
    call CopyBoxMap
    ld hl, SceneOBJPalettes     ; built-in colors: the base the song may change
    ld de, wSceneObjPalBase
    ld b, SCENE_OBJ_PALS * 8
    call CopyBytes
    ld a, [wSceneBank]
    rombank
    ld hl, SceneBGPalette
    ld de, wSceneBGPalBase
    ld b, 8
    call CopyBytes

    ld a, SCENE_SHOW_ALL
    ld [wSceneShowBase], a
    xor a
    ld [wSceneDefError], a
    ld hl, wSceneInitHook
    ld b, 4                     ; wSceneInitHook, wSceneUpdateHook
    call FillBytes
    pop hl
    ld de, SONGHDR_SCENE_DEF
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a
    or h
    call nz, ReadSceneDef

    ld a, BCPSF_INC             ; OBJ palettes 0-5
    ldh [rOCPS], a
    ld hl, wSceneObjPalBase
    ld b, SCENE_OBJ_PALS * 8
.objPal
    ld a, [hli]
    ldh [rOCPD], a
    dec b
    jr nz, .objPal
    ld a, BCPSF_INC | SCENE_PAL_BG * 8
    ldh [rBCPS], a
    ld hl, wSceneBGPalBase
    ld b, 8
.bgPal
    ld a, [hli]
    ldh [rBCPD], a
    dec b
    jr nz, .bgPal

    ld hl, wSceneUser
    ld b, SCENE_USER_SIZE
    xor a
    call FillBytes
    call SceneReset
    ld a, [wSceneShowBase]
    and SCENE_SHOW_WINDOWS
    jr z, .noWindows
    xor a                       ; windows of bar 0, written right away
    call ComputeWindows
    call SceneVBlank.windows
.noWindows
    xor a                       ; the palettes are uploaded already
    ld [wScenePalDirty], a
    ld [wSceneObjDirty], a
    ld hl, wSceneInitHook
    ld a, [hli]
    ld h, [hl]
    ld l, a
    or h
    ret z
    jp hl

; hl = scene definition (song bank mapped, LCD off): see scene.inc.
ReadSceneDef:
    ld a, [hli]
    and a
    ASSERT SDEF_END == 0
    ret z
    cp SDEF_SHOW
    jr z, .show
    cp SDEF_TILES
    jr z, .tiles
    cp SDEF_BOX
    jr z, .box
    cp SDEF_BGPAL
    jr z, .bgPal
    cp SDEF_OBJPAL
    jr z, .objPal
    cp SDEF_INIT
    jr z, .init
    cp SDEF_UPDATE
    jr z, .update
    ld a, 1                     ; unknown: stop here
    ld [wSceneDefError], a
    ret

.show
    ld a, [hli]
    ld [wSceneShowBase], a
    jr ReadSceneDef

.init
    ld de, wSceneInitHook
    jr .hook
.update
    ld de, wSceneUpdateHook
.hook
    ld a, [hli]
    ld [de], a
    inc de
    ld a, [hli]
    ld [de], a
    jr ReadSceneDef

.tiles                          ; dw src, db first, db count
    ld e, [hl]
    inc hl
    ld d, [hl]
    inc hl
    ld a, [hli]
    ld c, [hl]
    inc hl
    push hl
    call TileAddress            ; hl = VRAM address of scene tile a
    ld a, 1
    ldh [rVBK], a
.tile
    ld b, 16
.byte
    ld a, [de]
    inc de
    ld [hli], a
    dec b
    jr nz, .byte
    dec c
    jr nz, .tile
    xor a
    ldh [rVBK], a
    pop hl
    jr ReadSceneDef

.box                            ; dw map, dw attr
    ld a, [hli]
    ld c, a
    ld a, [hli]
    ld b, a
    push hl
    ld h, b
    ld l, c
    ld de, SCENE_FIRST_TILE     ; scene tile -> VRAM tile
    call CopyBoxMap
    pop hl
    ld a, [hli]
    ld c, a
    ld a, [hli]
    ld b, a
    push hl
    ld h, b
    ld l, c
    ld a, 1
    ldh [rVBK], a
    ld de, SCENE_ATTR_BG << 8   ; | bank 1, palette 4
    call CopyBoxMap
    xor a
    ldh [rVBK], a
    pop hl
    jr ReadSceneDef

.bgPal                          ; dw src
    ld de, wSceneBGPalBase
    ld b, 8
    call CopyFromPointer
    jp ReadSceneDef
.objPal                         ; dw src, db first, db count
    push hl
    inc hl
    inc hl
    ld a, [hli]                 ; de = wSceneObjPalBase + first * 8
    add a
    add a
    add a
    add LOW(wSceneObjPalBase)
    ld e, a
    adc HIGH(wSceneObjPalBase)
    sub e
    ld d, a
    ld a, [hl]                  ; b = count * 8
    add a
    add a
    add a
    ld b, a
    pop hl
    call CopyFromPointer
    inc hl                      ; first, count
    inc hl
    jp ReadSceneDef

; hl -> dw src: copy b bytes from src to de -> hl after the pointer
CopyFromPointer:
    ld a, [hli]
    ld c, a
    ld a, [hli]
    push hl
    ld h, a
    ld l, c
    call CopyBytes
    pop hl
    ret

; a = scene tile -> hl = its VRAM address (bank 1)
TileAddress:
    add SCENE_FIRST_TILE
    ld l, a
    ld h, 0
    REPT 4
    add hl, hl
    ENDR
    ld a, h
    add HIGH($8000)
    ld h, a
    ret

; hl -> de, b bytes (b > 0)
CopyBytes:
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, CopyBytes
    ret

; hl = b bytes of a (b > 0)
FillBytes:
    ld [hli], a
    dec b
    jr nz, FillBytes
    ret

; hl = 9 x 7 bytes -> window map rows 2-8, columns 0-8 (current VRAM bank),
; each byte + e, then | d
CopyBoxMap:
    ld bc, $9C00 + 2 * 32
.loop
    ld a, [hli]
    add e
    or d
    ld [bc], a
    inc bc
    ld a, c
    and 31
    cp 9
    jr nz, .loop
    ld a, c                     ; next row
    add 32 - 9
    ld c, a
    adc b
    sub c
    ld b, a
    cp HIGH($9C00 + 9 * 32)
    jr nz, .loop
    ld a, c
    cp LOW($9C00 + 9 * 32)
    jr nz, .loop
    ret

; Everything back to "song not started, default scene off".
SceneReset:
    xor a
    ld [wSceneOn], a
    ld [wSceneArms], a
    ld [wScenePtr], a
    ld [wScenePtr + 1], a
    ld [wSceneBase], a
    ld [wSceneBase + 1], a
    ld [wSceneWinDirty], a
    ld [wSceneBeatFrame], a
    ld [wSceneBeatFrame + 1], a
    ld [wSceneDelta], a
    ld [wSceneDrawn], a
    ld [wSceneTileHead], a
    ld [wSceneTileTail], a
    ld [wSceneCellHead], a
    ld [wSceneCellTail], a
    ASSERT MASCOT_YELLOW == 0
    ld [wSceneMascotPal], a
    ld hl, wSceneEq
    ld b, 8
.eq
    ld [hli], a
    dec b
    jr nz, .eq
    dec a                       ; $FF
    ld [wSceneEmote], a
    ld [wSceneBeat], a
    ld [wSceneFrame], a
    ld [wSceneFrame + 1], a
    ld a, BLINK_PERIOD
    ld [wSceneBlink], a
    ld a, [wSceneShowBase]
    ld [wSceneShow], a
    ld a, [wCombo]
    ld [wScenePrevCombo], a
    ld hl, wAudioTrigCount
    ld de, wScenePrevTrig
    ld b, 4
.trig
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .trig
    call DefaultPalette
    jp HideSprites

; The base colors (the definition's, else the built-in ones) -> wScenePal and
; wSceneObjPal; upload them in the next VBlanks (OBJ palettes only if they
; changed: they are uploaded one per VBlank).
DefaultPalette:
    ld hl, wSceneBGPalBase
    ld de, wScenePal
    ld b, 8
    call CopyBytes
    ld a, 1
    ld [wScenePalDirty], a
    ld hl, wSceneObjPalBase
    ld de, wSceneObjPal
    ld c, 1                     ; c = bit of this palette
.objPal
    push hl
    push de
    ld b, 8
.compare
    ld a, [de]
    cp [hl]
    jr nz, .changed
    inc hl
    inc de
    dec b
    jr nz, .compare
    pop de
    pop hl
    jr .next
.changed
    pop de
    pop hl
    push hl
    ld b, 8
    call CopyBytes              ; de += 8
    pop hl
    ld a, [wSceneObjDirty]
    or c
    ld [wSceneObjDirty], a
    ld a, e
    sub 8
    ld e, a
    ld a, d
    sbc 0
    ld d, a
.next
    ld a, 8
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, 8
    add e
    ld e, a
    adc d
    sub e
    ld d, a
    sla c
    bit SCENE_OBJ_PALS, c
    jr z, .objPal
    ret

; =============================================================================
; SceneStartSong: hl = song header (song bank mapped).
; =============================================================================
SceneStartSong::
    push hl
    call SceneReset
    pop hl
    push hl
    ld de, SONGHDR_LEAD         ; the music starts after the lead-in: the
    add hl, de                  ; script's waits and beat 0 start there
    ld a, [hl]
    ld [wSceneLead], a
    ld [wSceneBase], a
    ld [wSceneBeatFrame], a
    pop hl
    ld de, SONGHDR_BPM
    add hl, de
    ld a, [hli]
    ld [wSceneBpm], a
    ld a, [hli]
    ld [wSceneBpm + 1], a
    xor a
    ld [wSceneStep], a
    ld [wSceneStep + 1], a
    ld [wSceneStep + 2], a
    inc hl
    inc hl
    ASSERT SONGHDR_METERS == SONGHDR_BPM + 4
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    push hl
    or e
    jr z, .tempo                ; no meter map
    ld hl, METERMAP_STEP        ; the exact tempo (0 = none: by the BPM)
    add hl, de
    ld de, wSceneStep
    ld c, 3
.step
    ld a, [hli]
    ld [de], a
    inc de
    dec c
    jr nz, .step
.tempo
    farcall SceneTempo
    pop hl
    ASSERT SONGHDR_SCENE == SONGHDR_METERS + 4
    inc hl
    inc hl
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld [wScenePtr], a
    ld a, h
    ld [wScenePtr + 1], a
    or l
    ret nz                      ; a script: it shows the default scene itself
    ld a, 1                     ; no script: just the default scene
    ld [wSceneOn], a
    ret

; =============================================================================
; SceneUpdate: main loop, after PlayfieldUpdate.
; =============================================================================
SceneUpdate::
    xor a
    ld [wSceneDelta], a
    ld a, [wSongFrame]
    ld e, a
    ld a, [wSongFrame + 1]
    ld d, a
    and e
    inc a
    jr z, .animate              ; $FFFF: the song clock has not started
    ld hl, wSceneFrame          ; bc = frames since the last update
    ld a, e
    sub [hl]
    ld c, a
    ld [hl], e
    inc hl
    ld a, d
    sbc [hl]
    ld b, a
    ld [hl], d
    or c
    jr z, .script
    ld a, b                     ; wSceneDelta = min(frames, 255)
    and a
    ld a, c
    jr z, .delta
    ld a, 255
.delta
    ld [wSceneDelta], a
    call AdvanceBeat
.script
    call RunScript
.animate
    ld a, [wSceneShow]
    and SCENE_SHOW_MASCOT | SCENE_SHOW_EQ
    call nz, Animate
    ld hl, wSceneUpdateHook     ; the song's own animation
    ld a, [hli]
    ld h, [hl]
    ld l, a
    or h
    call nz, .hook
    jp DrawSprites
.hook
    jp hl

; bc = frames to advance (> 0), de = song frame now.
AdvanceBeat:
    push de
.frame
    ld hl, wSceneStep
    ld de, wScenePhase
    ld a, [de]
    add [hl]
    ld [de], a
    inc de
    inc hl
    ld a, [de]
    adc [hl]
    ld [de], a
    inc de
    inc hl
    ld a, [de]
    adc [hl]
    ld [de], a
    inc de
    ld a, [de]
    adc 0
    ld [de], a
    dec bc
    ld a, b
    or c
    jr nz, .frame
    pop de
    ld a, [wScenePhase + 3]     ; a new beat?
    ld hl, wSceneBeat
    cp [hl]
    ret z
    ld [hl], a
    ld a, e
    ld [wSceneBeatFrame], a
    ld a, d
    ld [wSceneBeatFrame + 1], a
    ; fall through

; A beat started: lift the equalizer, every WINDOW_BEATS beats new windows.
OnBeat:
    ld hl, wSceneEq
    ld b, 8
.eq
    call Rand
    add EQ_BEAT
    cp [hl]
    jr c, .keep
    ld [hl], a
.keep
    inc hl
    dec b
    jr nz, .eq
    ld a, [wSceneShow]
    and SCENE_SHOW_WINDOWS
    ret z
    ld a, [wSceneBeat]
    ASSERT WINDOW_BEATS == 4
    ld b, a
    and WINDOW_BEATS - 1
    ret nz
    ld a, b
    rrca
    rrca
    call ComputeWindows
    ld a, 1
    ld [wSceneWinDirty], a
    ret

; a = bar -> wSceneWin: cell i gets flip pattern (bar + 3 i) & 3 (none, X, Y, XY)
ComputeWindows:
    ld c, a
    ld hl, wSceneWin
    ld b, NUM_BODY_CELLS
.cell
    ld a, c
    and 3
    swap a
    add a                       ; bit 0 -> X flip ($20), bit 1 -> Y flip ($40)
    or SCENE_ATTR_BG
    ld [hli], a
    ld a, c
    add 3
    ld c, a
    dec b
    jr nz, .cell
    ret

; a = 0-31 (clobbers c)
Rand:
    ld a, [wSceneRand]
    ld c, a
    add a
    add a
    add c
    inc a                       ; x * 5 + 1
    ld [wSceneRand], a
    rrca
    rrca
    rrca
    and 31
    ret

; Blink, arms, equalizer (decay; kicks from presses and music notes).
Animate:
    ld hl, wSceneBlink
    dec [hl]
    jr nz, .blinkOk
    ld [hl], BLINK_PERIOD
.blinkOk
    ld hl, wSceneArms
    ld a, [hl]
    and a
    jr z, .armsOk
    dec [hl]
.armsOk
    ld hl, wSceneEq
    ld b, 8
.decay
    ld a, [hl]
    sub EQ_DECAY
    jr nc, .decayOk
    xor a
.decayOk
    ld [hli], a
    dec b
    jr nz, .decay

    ld a, [wCombo]              ; a hit: the combo went up (or on)
    ld hl, wScenePrevCombo
    cp [hl]
    ld [hl], a
    jr z, .noHit
    and a
    jr z, .noHit
    ld a, ARMS_FRAMES
    ld [wSceneArms], a
.noHit

    ldh a, [hJoyPressed]        ; presses: their lane's two bars
    ld b, a
    ld d, EQ_PRESS
    ld e, EQ_PRESS2
    ld hl, wSceneEq
    bit PADB_SELECT, b
    call nz, KickPair
    inc hl
    inc hl
    bit PADB_START, b
    call nz, KickPair
    inc hl
    inc hl
    bit PADB_B, b
    call nz, KickPair
    inc hl
    inc hl
    bit PADB_A, b
    call nz, KickPair

    ld hl, wAudioTrigCount      ; music notes: channel n -> bars 2n, 2n + 1
    ld de, wScenePrevTrig
    ld b, 0
.trig
    ld a, [de]
    cp [hl]
    jr z, .same
    ld a, [hl]
    ld [de], a
    push hl
    push de
    ld a, b
    add LOW(wSceneEq)
    ld l, a
    ld h, HIGH(wSceneEq)
    ASSERT HIGH(wSceneEq) == HIGH(wSceneEq + 7)
    ld d, EQ_NOTE
    ld e, EQ_NOTE2
    call KickPair
    pop de
    pop hl
.same
    inc hl
    inc de
    inc b
    inc b
    ld a, b
    cp 8
    jr nz, .trig
    ret

; hl = first bar of a pair: bar 0 >= d + rand, bar 1 >= e + rand. Keeps b de hl.
KickPair:
    call Rand
    add d
    cp [hl]
    jr c, .first
    ld [hl], a
.first
    inc hl
    call Rand
    add e
    cp [hl]
    jr c, .second
    ld [hl], a
.second
    dec hl
    ret

; =============================================================================
; DrawSprites: the default scene's sprites into wShadowOAM (or hide them).
; =============================================================================
; A component writes only its own OAM slots, and only while it is shown; when
; it stops being shown its slots are hidden once. The other slots are the
; song's (its update hook draws them).
DrawSprites:
    ld a, [wSceneOn]
    and a
    jr z, .shown
    ld a, [wSceneShow]
.shown
    and SCENE_SHOW_MASCOT | SCENE_SHOW_EQ | SCENE_SHOW_STARS
    ld c, a
    ld hl, wSceneDrawn
    ld b, [hl]
    ld [hl], c
    cpl
    and b                       ; drawn last time, not now: hide
    ld c, a
    and SCENE_SHOW_MASCOT
    jr z, .keepMascot
    ld a, SLOT_BUBBLE
    ld b, SLOT_EQ_LOW - SLOT_BUBBLE
    call SceneHideSlots
.keepMascot
    bit 1, c
    ASSERT SCENE_SHOW_EQ == 1 << 1
    jr z, .keepEq
    ld a, SLOT_EQ_LOW
    ld b, SLOT_STARS - SLOT_EQ_LOW
    call SceneHideSlots
.keepEq
    bit 2, c
    ASSERT SCENE_SHOW_STARS == 1 << 2
    jr z, .keepStars
    ld a, SLOT_STARS
    ld b, NUM_STARS
    call SceneHideSlots
.keepStars
    ld a, [wSceneDrawn]
    and SCENE_SHOW_MASCOT
    call nz, DrawMascot
    ld a, [wSceneDrawn]
    and SCENE_SHOW_EQ
    call nz, DrawEq
    ld a, [wSceneDrawn]
    and SCENE_SHOW_STARS
    ret z
    jp DrawStars

; The emote bubble and the mascot (slots 0-5).
DrawMascot:
    ld a, [wScenePhase + 2]     ; bounce: by the position inside the beat
    rrca
    rrca
    rrca
    and 31
    add LOW(BounceTable)
    ld l, a
    adc HIGH(BounceTable)
    sub l
    ld h, a
    ld a, MASCOT_Y + OAM_YOFS
    sub [hl]
    ld b, a                     ; b = OAM y of the mascot's top row

    ld hl, wShadowOAM + SLOT_BUBBLE * 4
    ld a, [wSceneEmote]
    cp EMOTE_COUNT
    jr nc, .noBubble
    ld c, a
    ld a, [wSceneEmoteEnd]      ; still due? frame < end
    ld e, a
    ld a, [wSceneEmoteEnd + 1]
    ld d, a
    ld a, [wSceneFrame]
    sub e
    ld a, [wSceneFrame + 1]
    sbc d
    jr c, .bubble
    ld a, $FF
    ld [wSceneEmote], a
.noBubble
    ld [hl], 0
    ld l, LOW(wShadowOAM + (SLOT_BUBBLE + 1) * 4)
    ld [hl], 0
    ld l, LOW(wShadowOAM + SLOT_MASCOT * 4)
    jr .mascot
.bubble
    ld a, c                     ; de = SceneEmoteTiles + 3 * emote
    add a
    add c
    add LOW(SceneEmoteTiles)
    ld e, a
    adc HIGH(SceneEmoteTiles)
    sub e
    ld d, a
    ld a, b
    sub 8
    ld c, a
    ld [hli], a
    ld [hl], MASCOT_X + OAM_XOFS
    inc l
    ld a, [de]
    inc de
    ld [hli], a
    ld [hl], SCENE_ATTR_BANK1 | OPAL_BUBBLE
    inc l
    ld a, c
    ld [hli], a
    ld [hl], MASCOT_X + 8 + OAM_XOFS
    inc l
    ld a, [de]
    inc de
    ld [hli], a
    ld a, [de]
    or SCENE_ATTR_BANK1 | OPAL_BUBBLE
    ld [hli], a

.mascot
    ld c, T_MASCOT_TOP
    ld a, [wSceneBlink]
    cp BLINK_FRAMES
    jr nc, .eyesOpen
    inc c
.eyesOpen
    ld a, [wSceneArms]
    and a
    jr z, .armsDown
    inc c
    inc c
.armsDown
    ld a, [wSceneMascotPal]
    or SCENE_ATTR_BANK1
    ld e, a
    call .mascotRow
    ld a, b
    add 8
    ld b, a
    ld c, T_MASCOT_BOTTOM
    jp .mascotRow

; The equalizer (slots 6-21).
DrawEq:
    ld hl, wShadowOAM + SLOT_EQ_LOW * 4
    ld de, wSceneEq
    ld c, 0
.bar
    ld a, [de]
    inc de
    push de
    swap a
    and $0F
    ld b, a                     ; b = height in 2-px steps (0-8)
    ld a, c
    add LOW(EqAttrs)
    ld e, a
    adc HIGH(EqAttrs)
    sub e
    ld d, a
    ld a, [de]
    ld d, a                     ; d = attributes
    ld a, c
    add a
    add a
    add a
    add EQ_X + OAM_XOFS
    ld e, a                     ; e = OAM x
    ld a, b                     ; lower sprite: 2-8 px, or full under an upper one
    and a
    jr z, .lowHide
    cp 5
    ld a, T_EQ_FULL
    jr nc, .lowTile
    ld a, b
    add T_EQ_2 - 1
.lowTile
    ld [hl], EQ_Y_LOW + OAM_YOFS
    inc l
    ld [hl], e
    inc l
    ld [hli], a
    ld [hl], d
    jr .upper
.lowHide
    ld [hl], 0
.upper
    ld a, l
    and $FC
    add (SLOT_EQ_HIGH - SLOT_EQ_LOW) * 4
    ld l, a
    ld a, b                     ; upper sprite: the part above 8 px
    sub 5
    jr c, .highHide
    add T_EQ_2
    ld [hl], EQ_Y_HIGH + OAM_YOFS
    inc l
    ld [hl], e
    inc l
    ld [hli], a
    ld [hl], d
    jr .barDone
.highHide
    ld [hl], 0
.barDone
    ld a, l
    and $FC
    sub (SLOT_EQ_HIGH - SLOT_EQ_LOW - 1) * 4
    ld l, a
    pop de
    inc c
    ld a, c
    cp 8
    jr nz, .bar
    ret

; The stars (slots 22-29).
DrawStars:
    ld hl, wShadowOAM + SLOT_STARS * 4
    ld de, SceneStars
    ld b, NUM_STARS
.star
    ld a, [de]                  ; y, x
    inc de
    ld [hli], a
    ld a, [de]
    inc de
    ld [hli], a
    ldh a, [hFrameCounter]      ; c = (frame + phase) & 127
    ld c, a
    ld a, [de]
    inc de
    add c
    and 127
    ld c, a
    ld a, [de]                  ; sparkles?
    inc de
    and a
    ld a, T_STAR_DOT
    jr z, .starTile
    ld a, c
    cp STAR_SPARKLE
    ld a, T_STAR_DOT
    jr c, .starTile
    ld a, c
    cp STAR_SPARKLE_END
    ld a, T_STAR_PLUS
    jr c, .starTile
    ld a, T_STAR_DOT
.starTile
    ld [hli], a
    ld [hl], SCENE_ATTR_BANK1 | OPAL_BUBBLE
    inc l
    ld a, c
    cp STAR_HIDDEN
    jr nc, .starShown
    ld a, l
    sub 4
    ld l, a
    ld [hl], 0
    add 4
    ld l, a
.starShown
    dec b
    jr nz, .star
    ret

; b = OAM y, c = left tile, e = attributes; two sprites at hl (right = X flip)
DrawMascot.mascotRow
    ld a, b
    ld [hli], a
    ld [hl], MASCOT_X + OAM_XOFS
    inc l
    ld a, c
    ld [hli], a
    ld a, e
    ld [hli], a
    ld a, b
    ld [hli], a
    ld [hl], MASCOT_X + 8 + OAM_XOFS
    inc l
    ld a, c
    ld [hli], a
    ld a, e
    or OAMF_XFLIP
    ld [hli], a
    ret

; Hide all of the scene's sprites (y = 0), the song's slots too.
HideSprites:
    ld a, OAM_SCENE_FIRST
    ld b, SCENE_SLOTS
    ; fall through
; a = first slot, b = count (> 0): hide them (y = 0).
SceneHideSlots::
    add a
    add a
    add LOW(wShadowOAM)
    ld l, a
    ld h, HIGH(wShadowOAM)
    xor a
.loop
    ld [hli], a
    inc l
    inc l
    inc l
    dec b
    jr nz, .loop
    ret

; hl = metasprite (db count, then count x db dy, dx, scene tile, attributes),
; b = y, c = x (screen pixels), a = first slot -> a = the next slot.
SceneDrawMetasprite::
    add a
    add a
    add LOW(wShadowOAM)
    ld e, a
    ld d, HIGH(wShadowOAM)
    ld a, [hli]
    and a
    jr z, .done
    ld [wSceneMetaCount], a
.sprite
    ld a, [hli]
    add b
    add OAM_YOFS
    ld [de], a
    inc e
    ld a, [hli]
    add c
    add OAM_XOFS
    ld [de], a
    inc e
    ld a, [hli]
    add SCENE_FIRST_TILE
    ld [de], a
    inc e
    ld a, [hli]
    or SCENE_ATTR_BANK1
    ld [de], a
    inc e
    ld a, [wSceneMetaCount]
    dec a
    ld [wSceneMetaCount], a
    jr nz, .sprite
.done
    ld a, e
    sub LOW(wShadowOAM)
    rrca
    rrca
    ret
ASSERT LOW(wShadowOAM) == 0

; -> a = 0-255
SceneRand::
    call Rand
    ld a, [wSceneRand]
    ret

; Mascot height (px) by the position inside the beat (32 steps): a parabola,
; on the ground for the first 1/16 beat (the frame the beat starts on)
BounceTable:
    db 0, 0, 1, 1, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5
    db 5, 5, 5, 5, 4, 4, 4, 4, 3, 3, 3, 2, 2, 1, 1, 0

; Equalizer bar attributes: SELECT / START (4), B (2), A (2) colors
EqAttrs:
    db SCENE_ATTR_BANK1 | OPAL_EQ_SEL, SCENE_ATTR_BANK1 | OPAL_EQ_SEL
    db SCENE_ATTR_BANK1 | OPAL_EQ_SEL, SCENE_ATTR_BANK1 | OPAL_EQ_SEL
    db SCENE_ATTR_BANK1 | OPAL_EQ_B, SCENE_ATTR_BANK1 | OPAL_EQ_B
    db SCENE_ATTR_BANK1 | OPAL_EQ_A, SCENE_ATTR_BANK1 | OPAL_EQ_A

; =============================================================================
; SceneVBlank: after OAM DMA. What changed: the box palette (8 bytes), up to
; SCENE_VBL_OBJPALS OBJ palettes, up to SCENE_VBL_TILES queued tiles (GDMA),
; up to SCENE_VBL_CELLS queued box cells, the skyline windows (NUM_BODY_CELLS
; attribute bytes).
; =============================================================================
SceneVBlank::
    ld a, [wScenePalDirty]
    and a
    call nz, .bgPal
    ld a, [wSceneObjDirty]
    and a
    call nz, .objPals
    ld a, [wSceneTileTail]
    ld hl, wSceneTileHead
    cp [hl]
    call nz, .tiles
    ld a, [wSceneCellTail]
    ld hl, wSceneCellHead
    sub [hl]
    call nz, .cells
    ld a, [wSceneWinDirty]
    and a
    ret z
.windows
    ld a, 1
    ldh [rVBK], a
    ld hl, wSceneWin
    FOR I, NUM_BODY_CELLS
    ld a, [hli]
    ld [BODY_CELL_{d:I}], a
    ENDR
    xor a
    ldh [rVBK], a
    ld [wSceneWinDirty], a
    ret

.bgPal
    ld a, BCPSF_INC | SCENE_PAL_BG * 8
    ldh [rBCPS], a
    ld hl, wScenePal
    REPT 8
    ld a, [hli]
    ldh [rBCPD], a
    ENDR
    xor a
    ld [wScenePalDirty], a
    ret

.objPals                        ; a = dirty mask (bit n = OBJ palette n)
    ld e, a
    ld d, 1                     ; d = bit of palette b
    ld b, 0
    ld c, SCENE_VBL_OBJPALS
.objPal
    srl e
    jr nc, .objNext
    ld a, b
    add a
    add a
    add a
    ld l, a
    or BCPSF_INC
    ldh [rOCPS], a
    ld a, l
    add LOW(wSceneObjPal)
    ld l, a
    adc HIGH(wSceneObjPal)
    sub l
    ld h, a
    REPT 8
    ld a, [hli]
    ldh [rOCPD], a
    ENDR
    ld a, d
    cpl
    ld hl, wSceneObjDirty
    and [hl]
    ld [hl], a
    dec c
    ret z
.objNext
    sla d
    inc b
    ld a, e
    and a
    jr nz, .objPal
    ret

; Queued tiles: GDMA from the song's bank, at most SCENE_VBL_TILES. A job
; that doesn't fit stays at the head of the queue with what is left.
.tiles
    ld a, [wSceneBank]
    rombank                     ; the VBlank handler maps the old bank back
    ld a, 1
    ldh [rVBK], a
    ld c, SCENE_VBL_TILES       ; c = tiles left for this VBlank
.job
    ld a, [wSceneTileHead]
    and SCENE_TILE_JOBS - 1
    add a
    add a
    add LOW(wSceneTileQ)
    ld l, a
    ld h, HIGH(wSceneTileQ)
    ld a, [hli]
    ldh [rHDMA2], a             ; source
    ld e, a
    ld a, [hli]
    ldh [rHDMA1], a
    ld d, a
    ld a, [hli]                 ; first scene tile -> destination
    add SCENE_FIRST_TILE
    swap a
    ld b, a
    and $F0
    ldh [rHDMA4], a
    ld a, b
    and $0F
    or HIGH($8000)
    ldh [rHDMA3], a
    ld a, [hl]                  ; tiles now: min(count, c)
    cp c
    jr c, .whole
    ld a, c
.whole
    ld b, a
    dec a
    ldh [rHDMA5], a             ; GDMA: the CPU waits until it is done
    ld a, [hl]
    sub b
    ld [hl], a
    jr z, .jobDone
    dec hl                      ; the rest of the job: first += b, source += b * 16
    ld a, [hl]
    add b
    ld [hld], a
    ld a, b
    swap a
    ld b, a
    and $F0
    add e
    ld e, a
    ld a, b
    and $0F
    adc d
    ld [hld], a
    ld [hl], e
    jr .tilesDone               ; it used the rest of this VBlank's tiles
.jobDone
    ld hl, wSceneTileHead
    inc [hl]
    ld a, [wSceneTileTail]
    cp [hl]
    jr z, .tilesDone
    ld a, c
    sub b
    ld c, a
    jr nz, .job
.tilesDone
    xor a
    ldh [rVBK], a
    ret

; Queued box cells (a = queued, > 0), at most SCENE_VBL_CELLS.
.cells
    cp SCENE_VBL_CELLS + 1
    jr c, .cellCount
    ld a, SCENE_VBL_CELLS
.cellCount
    ld b, a
    ld a, [wSceneCellHead]
    ld c, a
.cell
    ld a, c
    and SCENE_CELL_JOBS - 1
    add a
    add a
    add LOW(wSceneCellQ)
    ld l, a
    ld h, HIGH(wSceneCellQ)
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    xor a
    ldh [rVBK], a
    ld a, [hli]
    ld [de], a                  ; tile (bank 0)
    ld a, 1
    ldh [rVBK], a
    ld a, [hl]
    ld [de], a                  ; attributes (bank 1)
    inc c
    dec b
    jr nz, .cell
    ld a, c
    ld [wSceneCellHead], a
    xor a
    ldh [rVBK], a
    ret

; hl = source (16-byte aligned, song bank), a = first scene tile, b = count
; -> carry = the queue is full (nothing queued). Main loop only.
SceneQueueTiles::
    ld c, a
    ld a, b
    and a
    ret z                       ; nothing to do (no carry)
    ld a, [wSceneTileHead]
    ld e, a
    ld a, [wSceneTileTail]
    ld d, a
    sub e
    cp SCENE_TILE_JOBS
    ccf
    ret c
    ld a, d                     ; the entry at the tail; the VBlank only reads
    and SCENE_TILE_JOBS - 1     ; entries before the tail
    add a
    add a
    add LOW(wSceneTileQ)
    ld e, a
    ld d, HIGH(wSceneTileQ)
    ld a, l
    ld [de], a
    inc e
    ld a, h
    ld [de], a
    inc e
    ld a, c
    ld [de], a
    inc e
    ld a, b
    ld [de], a
    ld hl, wSceneTileTail
    inc [hl]                    ; now the VBlank sees it
    and a
    ret

; b = column 0-8, c = row 0-6, d = scene tile, e = attributes (flips,
; priority) -> carry = the queue is full. Main loop only.
SceneQueueCell::
    ld a, c                     ; hl = $9C00 + (2 + row) * 32 + column
    swap a
    add a
    add b
    add LOW($9C00 + 2 * 32)
    ld l, a
    adc HIGH($9C00 + 2 * 32)
    sub l
    ld h, a
    ld a, [wSceneCellHead]
    ld c, a
    ld a, [wSceneCellTail]
    ld b, a
    sub c
    cp SCENE_CELL_JOBS
    ccf
    ret c
    ld a, b
    and SCENE_CELL_JOBS - 1
    add a
    add a
    add LOW(wSceneCellQ)
    ld c, a
    ld b, HIGH(wSceneCellQ)
    ld a, l
    ld [bc], a
    inc c
    ld a, h
    ld [bc], a
    inc c
    ld a, d
    add SCENE_FIRST_TILE
    ld [bc], a
    inc c
    ld a, e
    and $E0                     ; flips and priority
    or SCENE_ATTR_BG
    ld [bc], a
    ld hl, wSceneCellTail
    inc [hl]
    and a
    ret

; =============================================================================
; Script interpreter
; =============================================================================
RunScript:
    ld a, SCRIPT_BUDGET
    ld [wSceneBudget], a
    ld hl, wScenePtr
    ld a, [hli]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ; fall through
; hl = next command
SceneResume::
ScriptNext:
    ld a, [wSceneBudget]
    dec a
    jr z, .yield
    ld [wSceneBudget], a
    ld a, [hli]
    cp SCN_WAIT
    jr z, .wait
    cp SCN_DEFAULT
    jr z, .default
    cp SCN_EMOTE
    jp z, .emote
    cp SCN_ASM
    jp z, .asm
    cp SCN_JUMP
    jp z, .jump
    cp SCN_CALL
    jp z, .call
    cp SCN_SET
    jp z, .set
    cp SCN_TILES
    jp z, .queueTiles
    cp SCN_SHOW
    jp z, .show
    ld hl, 0                    ; SCN_END (or a bad command): stop
.yield
    ld a, l
    ld [wScenePtr], a
    ld a, h
    ld [wScenePtr + 1], a
    ret

.asm
    jp hl

.jump
    ld a, [hli]
    ld h, [hl]
    ld l, a
    jr ScriptNext

.wait                           ; due when frame >= base + F
    ld a, [wSceneBase]
    add [hl]
    ld e, a
    inc hl
    ld a, [wSceneBase + 1]
    adc [hl]
    ld d, a
    inc hl
    ld a, [wSceneFrame]
    sub e
    ld a, [wSceneFrame + 1]
    sbc d
    jr nc, ScriptNext
    dec hl
    dec hl
    dec hl
    jr .yield

.default
    push hl
    call SceneShowDefault
    pop hl
    jr ScriptNext

.call                           ; dw routine
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    push hl
    call .callDe
    pop hl
    jr ScriptNext
.callDe
    ld h, d
    ld l, e
    jp hl

.set                            ; db offset, db value
    ld a, [hli]
    add LOW(wSceneUser)
    ld e, a
    adc HIGH(wSceneUser)
    sub e
    ld d, a
    ld a, [hli]
    ld [de], a
    jp ScriptNext

.show                           ; db flags
    ld a, [hli]
    ld [wSceneShow], a
    jp ScriptNext

.queueTiles                     ; dw source, db first, db count
    push hl
    ld a, [hli]
    ld e, a
    ld a, [hli]
    ld d, a
    ld a, [hli]
    ld b, [hl]
    ld h, d
    ld l, e
    call SceneQueueTiles
    pop hl
    jr c, .full
    inc hl
    inc hl
    inc hl
    inc hl
    jp ScriptNext
.full                           ; try this command again next frame
    dec hl
    jp ScriptNext.yield

.emote                          ; db id, frames: shown until frame + frames
    ld a, [hli]
    cp EMOTE_COUNT
    jr c, .emoteOk
    ld a, $FF
.emoteOk
    ld [wSceneEmote], a
    ld a, [wSceneFrame]
    add [hl]
    ld [wSceneEmoteEnd], a
    ld a, [wSceneFrame + 1]
    adc 0
    ld [wSceneEmoteEnd + 1], a
    inc hl
    jp ScriptNext

; scene_default: show the default scene with its default colors.
SceneShowDefault:
    ld a, 1
    ld [wSceneOn], a
    ld a, [wSceneShowBase]
    ld [wSceneShow], a
    ld a, MASCOT_YELLOW
    ld [wSceneMascotPal], a
    ld a, $FF
    ld [wSceneEmote], a
    jp DefaultPalette

; From now on waits count from the start of the beat nearest to now, but
; never from before the music starts (during the lead-in: from beat 0).
SceneBaseAtBeat::
    ld a, [wScenePhase + 2]
    add a
    jr c, .nextBeat
    ld a, [wSceneBeatFrame]     ; in the first half of a beat: that beat
    ld l, a
    ld a, [wSceneBeatFrame + 1]
    ld h, a
    jr .set
.nextBeat                       ; in the second half: count frames to the next
    ld hl, wScenePhase
    ld c, [hl]
    inc hl
    ld d, [hl]
    inc hl
    ld e, [hl]
    ld hl, wSceneFrame
    ld a, [hli]
    ld h, [hl]
    ld l, a
.count
    inc hl
    ld a, [wSceneStep]
    add c
    ld c, a
    ld a, [wSceneStep + 1]
    adc d
    ld d, a
    ld a, [wSceneStep + 2]
    adc e
    ld e, a
    jr nc, .count
.set                            ; hl = that beat's song frame: at least the lead
    ld a, [wSceneLead]
    ld e, a
    ld a, l
    sub e
    ld a, h
    sbc 0
    jr nc, .store
    ld l, e
    ld h, 0
.store
    ld a, l
    ld [wSceneBase], a
    ld a, h
    ld [wSceneBase + 1], a
    ret

; a = OBJ palette * 4 + color (palettes 0-5), de = RGB555
SceneSetOBJColor::
    ld c, a
    add a
    add LOW(wSceneObjPal)
    ld l, a
    adc HIGH(wSceneObjPal)
    sub l
    ld h, a
    ld [hl], e
    inc hl
    ld [hl], d
    ld a, c                     ; dirty bit of palette c / 4
    srl a
    srl a
    ld b, a
    inc b
    ld a, 1
    jr .test
.shift
    add a
.test
    dec b
    jr nz, .shift
    ld hl, wSceneObjDirty
    or [hl]
    ld [hl], a
    ret

; a = color (0-3), de = RGB555
SceneSetBGColor::
    and 3
    add a
    add LOW(wScenePal)
    ld l, a
    ld h, HIGH(wScenePal)
    ASSERT HIGH(wScenePal) == HIGH(wScenePal + 7)
    ld [hl], e
    inc l
    ld [hl], d
    ld a, 1
    ld [wScenePalDirty], a
    ret

SECTION "Scene WRAM", WRAM0
wScenePtr::      dw             ; next script command, 0 = none
wSceneBase::     dw             ; script waits count from this song frame
wSceneLead:      db             ; the song's lead-in: the music starts at this frame
wSceneBudget:    db
wSceneOn::       db             ; 1 = the default scene (sprites) is shown
wSceneFrame::    dw             ; song frame of the last update ($FFFF: none yet)
wSceneStep:      ds 3           ; beats per frame (24-bit fraction)
wSceneBpm:       dw             ; the header's BPM (SceneTempo)
wScenePhase::    ds 4           ; beat position: 24-bit fraction, beat count
wSceneBeat::     db             ; beat count at the last update
wSceneBeatFrame: dw             ; song frame where that beat started
wSceneEmote::    db             ; EMOTE_* shown, $FF = none
wSceneEmoteEnd:  dw             ; ...until this frame (exclusive)
wSceneMascotPal:: db            ; OBJ palette of the mascot
wSceneEq::       ds 8           ; equalizer bar heights, 1/8 px
wSceneRand:      db
wScenePrevCombo: db
wScenePrevTrig:  ds 4
wSceneArms:      db             ; frames left with the arms up
wSceneBlink:     db             ; blink countdown
wScenePal::      ds 8           ; BG palette 4, uploaded when wScenePalDirty
wScenePalDirty:  db
wSceneWin:       ds NUM_BODY_CELLS ; attributes of the skyline body cells
wSceneWinDirty:  db
wSceneBank:      db             ; the song's ROM bank (GDMA source)
wSceneShowBase:  db             ; components shown after scene_default
wSceneShow::     db             ; components shown now (SCENE_SHOW_*)
wSceneDrawn:     db             ; components drawn by the last update
wSceneDelta::    db             ; song frames since the last update (<= 255)
wSceneDefError:: db             ; 1 = unknown entry in the scene definition
wSceneInitHook:  dw             ; (cleared together with wSceneUpdateHook)
wSceneUpdateHook: dw
wSceneMetaCount: db
wSceneBGPalBase: ds 8           ; colors restored by scene_default
wSceneObjPalBase: ds SCENE_OBJ_PALS * 8
wSceneObjPal:    ds SCENE_OBJ_PALS * 8 ; OBJ palettes 0-5, uploaded when dirty
wSceneObjDirty:  db             ; bit n = OBJ palette n changed
wSceneTileHead:  db             ; queues: the VBlank advances the head, the
wSceneTileTail:  db             ; main loop the tail (free-running counters)
wSceneCellHead:  db
wSceneCellTail:  db
wSceneUser::     ds SCENE_USER_SIZE ; the song's scene RAM

SECTION "Scene tile queue", WRAM0, ALIGN[5]
wSceneTileQ:     ds SCENE_TILE_JOBS * 4 ; dw source, db first tile, db count
ASSERT SCENE_TILE_JOBS * 4 == 32

SECTION "Scene cell queue", WRAM0, ALIGN[6]
wSceneCellQ:     ds SCENE_CELL_JOBS * 4 ; dw map address, db tile, db attributes
ASSERT SCENE_CELL_JOBS * 4 == 64
