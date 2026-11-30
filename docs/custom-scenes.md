# Per-song custom scenes

A song can bring **its own scene**: its own background art, sprites,
palettes and animation code, kept entirely in the song's files. That holds
for a song in `songs/` and for one in an
[expansion](expansions.md).
The engine never names a song, and an expansion song's art and code end up
only in its expansion's ROM.

The interface summary is in [engine-contract.md](engine-contract.md) ("Scene
API"); the macros and helpers are documented in `src/scene/scene.inc`.
Examples: `songs/scenes/test_scene_custom.asm` (every feature, for the
tests), `songs/scenes/sakura_ranbu.asm` (Sakura Ranbu: a crimson night, a
pagoda and a cherry tree, falling petals that a hit blows sideways, the sky
changing color by section), `songs/scenes/ikazuchi.asm` (Ikazuchi: a storm
over a castle, lightning on hits, a drum that spins on the beat) and
`songs/scenes/hotarubi.asm` (Hotarubi: a garden pond at night with a stone
lantern, fireflies and a ripple on every hit, the moon crossing the sky, the
sky fading from dusk to dawn).

## Three levels

| Use | What the song writes | Example |
|---|---|---|
| **Recolor** | a scene script only | colors and emotes from the script (First Steps, Neon Drive) |
| **Reskin** | a scene definition with graphics, components on | `songs/test_scene_skin.asm`: other mascot tiles and colors, animated by the default code |
| **Custom** | a definition with graphics and hooks, components off | Hotarubi: its own pond, moon, fireflies, ripples |

Mixing is allowed: a custom scene's script can turn one of the default
components on, like the **stars** (`scene_show SCENE_SHOW_STARS`).

## Resources

| Resource | Amount | Notes |
|---|---|---|
| Tiles | **40**: scene tiles 0–39 = VRAM bank 1 tiles 216–255 | Shared by BG and sprites. Swap more art in during play with the tile queue |
| Box | window map rows 2–8, columns 0–8: 9×7 cells, 72×56 px, screen x 88–159, y 16–71 | The box map includes the frame |
| BG palette | **1**: palette 4 (4 colors) | Every other BG palette is the playfield's. Keep color 0 (panel `#0c0e22`) for the margin and color 1 (navy `#262e66`) for the frame, so the box matches the panel; 2 and 3 are the picture's |
| OBJ palettes | 6: palettes 0–5 (3 colors each) | Most of a scene's color is in sprites |
| Sprites | OAM slots 0–31, 10 per line | Stay inside the box (lines 16–71, x 88–159): left of x 88 are the lanes, lines 119–126 are the key beams. There is no clipping: hide sprites that would leave the box |
| RAM | `wSceneUser`: 128 bytes, zeroed before the init hook at every start (Retry too) | Lay it out with `RSSET`/`RB`. Songs don't declare WRAM sections |
| ROM | the song's own bank (16 KiB with its music and chart) | The scene's art and code share it |
| Time | `SceneUpdate` ≤ 15 lines on average, hook included; VBlank work only through the queues | see [Measurements](#measurements) |

### Default components and their slots

| Flag | Draws | OAM slots | Tiles |
|---|---|---|---|
| `SCENE_SHOW_MASCOT` | mascot + emote bubble | 0–5 | `T_MASCOT_*` (scene 23–27), bubbles 33–35 |
| `SCENE_SHOW_EQ` | equalizer | 6–21 | `T_EQ_*` (28–32), OBJ palettes 3–5 |
| `SCENE_SHOW_STARS` | stars | 22–29 | `T_STAR_*` (37–38), OBJ palette 2 |
| `SCENE_SHOW_WINDOWS` | skyline window flips | — | attributes of the default box's `BODY_CELL_*` |

Slots 30–31 are never the engine's. A component that is off leaves its
slots alone (they are hidden once when it turns off). A component that is on
draws with whatever is in its tiles and palettes, so a song that keeps one
must keep its tiles (or replace them: a reskin).

## Writing one

### Files

```
songs/foo.py                  the score (songc), or songs/foo.asm by hand
songs/scenes/foo.asm          script + definition + hooks
songs/scenes/foo/*.png        art (indexed PNGs)
```

An expansion uses the same layout from its own folder (`foo.py`,
`scenes/foo.asm`, `scenes/foo/*.png`). songc includes the scene file in
the song's section and, when the file defines `<Name>_SceneDef:`, puts it in
the header (`song_begin`'s 10th argument). Hand-written songs pass it
themselves.

### Art (`tools/scenegfx.py`)

The build converts every `scenes/<stem>/*.png` into `build/scenes/<stem>/`
(`build/<name>/scenes/<stem>/` for the songs of the expansion <name>) and assembles the song with
`SONG_GFX_DIR` set to that folder. PNGs must be **indexed**: the palette index
is the color.

- `box*.png`: 72×56, indices 0–3 → `.2bpp` (unique tiles, flipped copies
  reused), `.map` and `.attr` (9×7), `.pal`.
- any other `*.png`: a sheet of 8×8 tiles, row by row. Index 4p + c is color c
  of OBJ palette p; c = 0 is transparent. → `.2bpp` (every tile), `.pal`
  (palettes 0 … highest used).
- `gfx.inc`: `SCENEGFX_<NAME>_TILES` (and `_PALS`) for every image.

The tool uses only the standard library. Drawing the PNGs is up to you;
Hotarubi's are drawn by a small Pillow script next to them
(`songs/scenes/hotarubi/make_art.py`).

### Scene file

```asm
INCLUDE "src/scene/scene.inc"
INCLUDE "{SONG_GFX_DIR}/gfx.inc"

Foo_SceneDef:
    scene_def_show   0                          ; no default components
    scene_def_tiles  FooBoxTiles, 0, SCENEGFX_BOX_TILES
    scene_def_tiles  FooSprites, 30, 4          ; any number of these
    scene_def_box    FooBoxMap, FooBoxAttr
    scene_def_bgpal  FooBoxPal
    scene_def_objpal FooSpritePal, 0, SCENEGFX_SPRITES_PALS
    scene_def_init   Foo_Init                   ; optional: LCD off, may write VRAM
    scene_def_update Foo_Update                 ; optional: every SceneUpdate
    scene_def_end

Foo_Scene:                                      ; the script (required by songc)
    scene_default                               ; the definition's colors and components
    scene_wait_beat 16
    scene_set FOO_MODE, 1                       ; wSceneUser + FOO_MODE = 1
    scene_tiles FooSprites + 4 * 16, 30, 4      ; queue 4 tiles
    scene_call Foo_Flash                        ; call code, then continue
    scene_show SCENE_SHOW_STARS                 ; turn a default component on
    scene_end

FooBoxMap:  INCBIN "{SONG_GFX_DIR}/box.map"
FooBoxAttr: INCBIN "{SONG_GFX_DIR}/box.attr"
FooBoxPal:  INCBIN "{SONG_GFX_DIR}/box.pal"
    scene_align_tiles                           ; tile data for the queue: 16-byte aligned
FooBoxTiles: INCBIN "{SONG_GFX_DIR}/box.2bpp"
```

Box map entries and metasprite tiles are **scene tile numbers (0–39)**: the
engine adds VRAM tile 216, bank 1 and palette 4.

### Hooks and frame order

```
GoToPlay   PlayfieldInit, LCD off,
           SceneInit (hl = header): built-in tiles, box, palettes; the
             definition's entries; wSceneUser = 0; the init hook
           LCD on, PlayfieldStartSong, SceneStartSong, AudioStartSong
SceneUpdate  advance the beat (wSceneDelta = frames since the last update)
             → script → default components' animation → update hook
             → default components' sprites
VBlank     PlayfieldVBlank → OAM DMA → SceneVBlank (palettes, tile queue,
           cell queue, windows) → AudioUpdate
```

- Hooks and `scene_call` code run from the song's bank. They may clobber
  `af bc de hl` and must not switch banks or write VRAM or palette registers
  (the init hook may write VRAM: the LCD is off).
- The update hook also runs before the clock starts (`wSceneFrame` =
  `$FFFF`) and while paused (`wSceneDelta` = 0).
- `SceneUpdate` does not run exactly once a frame (overruns): drive
  animation from `wSceneFrame`, `wScenePhase` (+2 = position in the beat,
  +3 = beat count, negative in the lead-in) and `wSceneDelta`, never by
  counting calls.
- `scene_default` restores the definition's colors (the built-in ones
  without a definition) and its component flags.

### Helpers

`SceneQueueTiles`, `SceneQueueCell`, `SceneSetBGColor`, `SceneSetOBJColor`,
`SceneDrawMetasprite`, `SceneHideSlots`, `SceneRand`, `SceneBaseAtBeat`;
details in `src/scene/scene.inc`. The queues hold 8 tile jobs and 16 cells;
a full queue returns carry and queues nothing (try again next update;
`scene_tiles` retries by itself). Jobs are done in order, at most
`SCENE_VBL_TILES` = 4 tiles, 8 cells and 1 OBJ palette per VBlank. A queued
tile change and the OAM written in the same update show in the same frame,
if they fit in one VBlank.

## Measurements

PyBoy, perfect autoplay (`tests/test_play_perf.py` covers expansion songs too):

| Song | `SceneUpdate` lines, avg / max | `SceneVBlank` lines, max | ends by line |
|---|---|---|---|
| First Steps (default scene + script) | 8.3 / 16 | 1 | 150 |
| Neon Drive (default scene + script) | 8.6 / 15 | 1 | 150 |

## Open points

1. **Animated box tiles need a known tile number.** `scenegfx` numbers box
   tiles by first appearance, so a song can't name one of them. A song
   that animates part of its box has to point those cells at a separately
   loaded tile from its init hook. A `scene_def_cells` entry, or a way to pin
   tiles in `scenegfx`, would make this declarative.
2. **No sprite clipping.** Sprites that drift out of the box would cover the
   lanes, so songs hide them near the edges themselves. A clipping variant
   of `SceneDrawMetasprite` (hide sprites outside the box) would help.
3. **One BG palette.** A daytime picture gets 2 free colors next to the
   panel and frame colors, so most of the color has to go in
   sprites. A second BG palette would have to come from the playfield.
4. **VBlank budget is shared, not enforced.** Palette uploads and tile
   streaming in the same VBlank can reach 2 lines. A common budget (fewer
   tiles in a VBlank that uploads palettes) would keep every VBlank at 1 line.
5. **Hit events.** Songs detect hits by watching `wCombo`, like the default
   mascot. A small hit counter or judgment event would be simpler.
6. **Lead-in beats.** `wScenePhase + 3` is negative during the lead-in;
   songs have to handle that themselves. A helper returning "beats since
   the music started, 0 before" would avoid that.

## Later

- Scene data in extra banks (larger animations): the queue would map that
  bank for its GDMA and the song's bank back.
- Metasprite export from sprite sheets in `scenegfx`.
- Shared scene code (`src/scene/lib/`) once a few custom scenes repeat
  patterns (falling petals, rain, drifting fireflies).
