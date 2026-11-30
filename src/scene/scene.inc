; Scene module: what song scene files (songs/scenes/*.asm, and the
; expansions' scenes/*.asm) may use besides the scene_* commands in song.inc.
; Implementation: src/scene/scene.asm. Design: docs/custom-scenes.md.
;
; Code after scene_asm, code called with scene_call, and the hooks of a scene
; definition run with the song's bank mapped. They may clobber af bc de hl,
; call the routines below and write the labels below. They must not switch
; ROM banks or rSVBK, and must not write VRAM or palette registers (except
; the init hook, which runs with the LCD off).
; scene_asm code returns to the script with scene_resume, or with
; `ld hl, <script label>` + `jp SceneResume` to continue somewhere else.
;
; Time
;   SceneBaseAtBeat   from now on, scene_wait_frame / scene_wait_beat count
;                     from the start of the beat nearest to now (the scene's
;                     time base; it is the start of the music, song frame
;                     SONG_LEAD, until a script moves it).
;                     Use it at the top of a loop body (see scene_rebase).
;   wSceneFrame       dw: the song frame of this update ($FFFF before the
;                     song clock starts)
;   wSceneDelta       db: song frames since the last update (0 while paused
;                     or before the clock starts; at most 255). SceneUpdate
;                     may run less than once a frame (overruns): animate from
;                     the clock, not by counting updates.
;   wScenePhase       4 bytes: +2 = position inside the beat (0-255),
;                     +3 = beat count mod 256 (negative during the lead-in)
;
; Colors
;   SceneSetBGColor   a = color (SCENE_COL_*, 0-3), de = RGB555: a color of
;                     the box's palette (BG palette 4), uploaded in VBlank.
;   SceneSetOBJColor  a = OBJ palette * 4 + color (palettes 0-5), de = RGB555
;   scene_default restores the colors (the definition's, else the built-in).
;   wSceneMascotPal   the mascot's OBJ palette: MASCOT_YELLOW / MASCOT_GREEN
;
; VRAM (queued, done in the next VBlanks, SCENE_VBL_* per VBlank)
;   SceneQueueTiles   hl = source (16-byte aligned, song bank), a = first
;                     scene tile (0-39), b = count (1-40) -> carry = queue
;                     full (nothing queued). A job larger than
;                     SCENE_VBL_TILES is spread over several VBlanks.
;   SceneQueueCell    b = column 0-8, c = row 0-6, d = scene tile (0-39),
;                     e = attributes (flips, priority; bank 1 and palette 4
;                     are added) -> carry = queue full
;
; Sprites (OAM slots 0-31 = wShadowOAM + slot * 4; the default components
; own theirs while shown: SCENE_SHOW_* in song.inc)
;   SceneDrawMetasprite  hl = metasprite, b = y, c = x (screen pixels of its
;                     origin), a = first slot -> a = next free slot.
;                     Metasprite: db count, then count x (db dy, dx, scene
;                     tile, attributes); OBJ VRAM bank 1 is added.
;   SceneHideSlots    a = first slot, b = count
;   SceneRand         -> a = 0-255
;
; RAM
;   wSceneUser        SCENE_USER_SIZE bytes for the song, zeroed before the
;                     init hook at every start (Retry too). Lay it out with
;                     RSSET/RB; songs must not declare their own WRAM.
;   wSceneShow        db: default components shown now (SCENE_SHOW_*)
;   wSceneDefError    db: 1 = the scene definition had an unknown entry

IF !DEF(SCENE_INC)
DEF SCENE_INC EQU 1

INCLUDE "song.inc"
INCLUDE "src/scene/scene_gfx.inc"

DEF SCENE_COL_SKY   EQU 2       ; colors of the box's BG palette
DEF SCENE_COL_LIGHT EQU 3       ; moon and lit windows
DEF MASCOT_YELLOW   EQU OPAL_MASCOT
DEF MASCOT_GREEN    EQU OPAL_MASCOT_GREEN

DEF SCENE_VBL_TILES EQU 4       ; tiles uploaded per VBlank at most (measured: ~0.15 line each)
DEF SCENE_VBL_CELLS EQU 8       ; box cells written per VBlank at most
DEF SCENE_VBL_OBJPALS EQU 1     ; OBJ palettes uploaded per VBlank at most
DEF SCENE_TILE_JOBS EQU 8       ; queue sizes
DEF SCENE_CELL_JOBS EQU 16
DEF SCENE_OBJ_PALS  EQU 6       ; OBJ palettes 0-5 are the scene's
DEF SCENE_FREE_SLOT EQU 30      ; OAM slots 30-31 are never used by the engine
DEF SCENE_SLOTS     EQU 32

; From here on, waits count from the beat nearest to now (see SceneBaseAtBeat;
; during the lead-in that is beat 0).
MACRO scene_rebase
    scene_asm
    call SceneBaseAtBeat
    scene_resume
ENDM

; ---------------------------------------------------------------------------
; Scene definition: <Name>_SceneDef in the song's bank (header field
; SONGHDR_SCENE_DEF; songc fills it in when the scene file defines the
; label). A list of entries, read by SceneInit with the LCD off:
;   scene_def_show FLAGS            default components shown (SCENE_SHOW_*);
;                                   without this entry: all of them
;   scene_def_tiles src, first, n   copy n tiles to scene tiles first..
;   scene_def_box map, attr         the box: 9 x 7 scene tiles and 9 x 7
;                                   attributes (flips, priority; bank 1 and
;                                   palette 4 are added)
;   scene_def_bgpal src             the box palette (4 x dw RGB555)
;   scene_def_objpal src, first, n  OBJ palettes first.. (n x 4 x dw)
;   scene_def_init label            called at the end of SceneInit (LCD off)
;   scene_def_update label          called by every SceneUpdate, after the
;                                   script and before the components' sprites
;   scene_def_end
; Anything not given stays the built-in scene's.
; ---------------------------------------------------------------------------
DEF SDEF_END    EQU 0
DEF SDEF_SHOW   EQU 1           ; db flags
DEF SDEF_TILES  EQU 2           ; dw src, db first, db count
DEF SDEF_BOX    EQU 3           ; dw map, dw attr
DEF SDEF_BGPAL  EQU 4           ; dw src
DEF SDEF_OBJPAL EQU 5           ; dw src, db first, db count
DEF SDEF_INIT   EQU 6           ; dw routine
DEF SDEF_UPDATE EQU 7           ; dw routine

MACRO scene_def_show
    ASSERT ((\1) & ~SCENE_SHOW_ALL) == 0, "scene_def_show: unknown flags"
    db SDEF_SHOW, \1
ENDM
MACRO scene_def_tiles
    ASSERT (\3) > 0 && (\2) >= 0 && (\2) + (\3) <= SCENE_TILES, "scene_def_tiles: scene tiles are 0-39"
    db SDEF_TILES
    dw \1
    db \2, \3
ENDM
MACRO scene_def_box
    db SDEF_BOX
    dw \1, \2
ENDM
MACRO scene_def_bgpal
    db SDEF_BGPAL
    dw \1
ENDM
MACRO scene_def_objpal
    ASSERT (\3) > 0 && (\2) >= 0 && (\2) + (\3) <= SCENE_OBJ_PALS, "scene_def_objpal: OBJ palettes are 0-5"
    db SDEF_OBJPAL
    dw \1
    db \2, \3
ENDM
MACRO scene_def_init
    db SDEF_INIT
    dw \1
ENDM
MACRO scene_def_update
    db SDEF_UPDATE
    dw \1
ENDM
MACRO scene_def_end
    db SDEF_END
ENDM

; Tile data for GDMA (SceneQueueTiles, scene_tiles) must start on 16 bytes.
MACRO scene_align_tiles
    ds align[4], $FF
ENDM

ENDC
