# Engine contract

How the engine's modules fit together: the routines and RAM they share, who
draws and runs what and when, and the data formats. Read
[how-it-works.md](how-it-works.md) first for the overview; the rules of the
game are in [game-design.md](game-design.md).

A module is free inside its own files, but the others rely on what is written
here. A change to a routine, a shared label or a format updates this document
in the same commit.

## Modules

| Module | What it does | Code | Tests |
|--------|--------------|------|-------|
| core | boot, screen changes, frame order, shared macros and formats | `src/core/`, `src/include/`, `tools/gen_song_list.py` | `tests/test_core.py`, `tests/test_integration.py`, `tools/tests/test_gen_song_list.py` |
| audio | sound driver, song clock | `src/audio/` | `tests/test_audio.py`, `tests/test_auto.py`, `tests/test_se.py` |
| playfield | lanes, notes, input, judgment, pause | `src/play/`, `gfx/make_gfx.py` | `tests/test_play*.py` |
| scene | the animation box: the default scene and custom scenes ([custom-scenes.md](custom-scenes.md)) | `src/scene/`, `gfx/scene/`, `tools/scenegfx.py` | `tests/test_scene*.py`, `tools/tests/test_scenegfx.py` |
| front end | title, options, song select, results | `src/menu/`, `gfx/menu/` | `tests/test_title.py`, `tests/test_options.py`, `tests/test_menu.py`, `tests/test_difficulty.py` |
| save | battery save | `src/save/` | `tests/test_save.py` |
| songc | the song compiler ([README](../tools/songc/README.md)) | `tools/songc/` | `tools/tests/test_songc_*.py` |
| songs | scores, scenes and their art | `songs/*.py`, `songs/scenes/` | `tests/test_songs.py`, `tests/test_demo.py` |

The `songs/test_*.asm` songs exist only for the tests; the song select hides
them.

Conventions for every module:

- Code that runs while a song plays goes in `ROM0` sections. Front-end and
  init code may live in `ROMX` ([Banked code](#banked-code-core)), and large
  **graphics data goes in `ROMX`** (ROM0 is small): map it with `rombank` and
  restore the previous bank (`hCurROMBank`) before returning.
- Each module has its own RAM and HRAM sections. Labels other modules may read
  end in `::`; everything else stays file-local.
- Routines may clobber `af bc de hl` unless stated otherwise, so callers save
  what they need. Interrupt handlers must preserve all registers.
- The CPU runs in **CGB double speed** (set by core before any init).

## Game flow, boot and frame order (core)

Screens (`hGameState`): `STATE_TITLE` (boot), `STATE_MENU` (song select),
`STATE_PLAY`, `STATE_RESULTS`, `STATE_OPTIONS`.

**Screen changes are requests.** `GoToTitle`, `GoToSongSelect`, `GoToOptions`,
`GoToResults`, `GoToPlay` (a = SongList index) only record the next screen and
return; the main loop performs the change right after the current Update
routine has returned. So call one and return normally (from banked code too).
What each change does:

| Routine | Does |
|---------|------|
| `GoToSongSelect` | stop audio, LCD off, clear shadow OAM, `MenuInit` (turns LCD on) |
| `GoToPlay` (a = SongList index) | stop audio, LCD off, clear OAM, map bank, pick the chart (`SongChart` for `wDifficulty` → `wPlayDiff`), `PlayfieldInit` (LCD on), LCD off again, `SceneInit` (hl = header), LCD back on with the playfield's LCDC, then `PlayfieldStartSong`, `SceneStartSong`, `AudioStartSong` (hl = header each). Also Retry. Sets `wCurrentSong` |
| `GoToResults` | stop audio, LCD off, clear OAM, `ResultsInit` (turns LCD on) |
| `GoToTitle` / `GoToOptions` | stop audio, LCD off, clear OAM, `TitleInit` / `OptionsInit` (turn LCD on) |

```
Start:  double speed → LCD off → clear VRAM → OAM DMA routine → AudioInit
        → SaveInit → title screen
VBlank: MENU:    MenuVBlank → OAM DMA → AudioUpdate
        PLAY:    PlayfieldVBlank → OAM DMA → SceneVBlank → AudioUpdate
        RESULTS: ResultsVBlank → OAM DMA → AudioUpdate
Main:   halt until hVBlankDone → MENU: AudioAutoUpdate, MenuUpdate
        | PLAY: PlayfieldUpdate, AudioAutoUpdate, SceneUpdate
        | RESULTS: ResultsUpdate
STAT:   PLAY only: PlayfieldStat
```

If an Update runs past the next VBlank, the main loop starts the next frame's
Update at once instead of halting (halting would wake at the play screen's
LYC split near the bottom of the screen, and every following frame would
start there, a few lines before VBlank).

Each screen's Init owns all of VRAM, palettes and LCDC while that screen is
active (it starts from whatever the last screen left). Shared OAM:
`wShadowOAM` (40 × 4 bytes) is copied to OAM every VBlank; in PLAY the scene
owns slots 0–31 (`OAM_SCENE_*`) and the playfield 32–39 (`OAM_PLAY_*`).

Core HRAM: `hFrameCounter` (dw, every VBlank), `hCurROMBank` (db),
`hVBlankDone` (db). Use the `rombank` macro (`core.inc`) to switch banks.
**During a song the song's bank stays mapped**; only switch banks outside play
and restore it afterwards.

## Banked code (core)

ROM0 is nearly full. **Front-end code (Menu*, Results*, Title*, Options*)
may live in ROMX**: the core calls those routines with `farcall` (main loop
and VBlank), which maps the routine's bank and restores the previous one.
Rules for banked code:

- Never map another bank yourself while running from ROMX (your own code
  would disappear). Use the ROM0 helpers instead:
  - `SongReadHeader` (a = SongList index, de = destination): copies the
    song's header (`SONGHDR_SIZEOF` bytes) to RAM.
  - `PreviewSong` (a = SongList index): starts a song's music as a preview,
    without the lead-in (`AudioStartMusic`); `AudioStopSong` stops it.
  - `SongChart` (hl = song header, in its mapped bank or a copy; a = wanted
    difficulty `DIFF_*`): the chart the song plays for it, the wanted one,
    else the closest easier one, else the closest harder one. Returns a = its
    difficulty, b = its level, de = the chart; keeps hl.
- **Difficulty:** `wDifficulty` (core WRAM) is the player's choice for the
  whole song select; `SaveInit` loads it and `SaveWriteResult` stores it.
  `wPlayDiff` is the difficulty of the chart being played (set by
  `GoToPlay`, used by the playfield and the results).
  - `farcall Label` for routines in other banks.
- Graphics in ROMX: copy them with code in the same bank as the data, or put
  the data in your code's bank.
- The front end's code and graphics share one ROMX bank:
  `SECTION FRAGMENT "Front end", ROMX`.
- Its row buffer lives in **WRAMX bank 1** (`$D000`). Nobody switches `rSVBK`
  (WRAM bank); if a module ever needs to, it must restore bank 1.
- Each screen's Init must load every tile it shows, in both VRAM banks: the
  play screen draws its lanes into bank 0 tiles 0–252 and bank 1 tiles 0–98
  (a song list cell pointing at bank 1 tile 0 once showed beat lines).
- The audio driver maps its song's bank by itself (`wAudioBank`), and the
  VBlank handler restores the interrupted code's bank. Play-screen code
  (playfield, scene, audio) stays in ROM0: it reads the song's bank directly.

## Audio API (`src/audio/`)

| Routine | In | Notes |
|---------|----|-------|
| `AudioInit` | — | Sound on, master volume, all channels silent |
| `AudioStartSong` | `hl` = song header | Reads `SONGHDR_AUDIO`, `SONGHDR_SOUNDS` and `SONGHDR_LEAD`; resets the song clock to 0 and starts every channel after the lead-in: the music's first frame plays at song frame `lead`. Also the **auto notes** of the chart being played (`wPlayDiff`, list from `SONGHDR_AUTOS`): `AudioAutoUpdate` plays them |
| `AudioStartMusic` | `hl` = song header | The same without the lead-in (song select preview): the clock starts at `lead` and the music plays at once, so `wSongFrame` means the same as in play. It also **autoplays** the chart that would play (`SongChart` for `wDifficulty`): every `chart_note` and `chart_hold` start plays its sound at its frame, as a perfect player would, since no one plays the notes in a preview, and so do the chart's auto notes. Events before `lead` are skipped. `AudioStartSong` and `AudioStopSong` turn autoplay off |
| `AudioStopSong` | — | Silence, stop the clock. A menu sound plays on |
| `AudioUpdate` | — | Called once per frame from VBlank. If playing: `wSongFrame++` first, then play everything due at that frame (channel bytecode, ending player sounds). Must be fast (it runs inside VBlank) |
| `AudioAutoUpdate` | — | Called once per frame from the main loop (core), right after the VBlank: in MENU before `MenuUpdate`, in PLAY right after `PlayfieldUpdate` (which reads the joypad first; VBlank can already end late on busy frames, so nothing more goes before that read). Plays the auto notes (and in a preview the chart's note sounds) whose frame is at or before `wSongFrame`, as player sounds (`AudioPlaySound`), at most 24 events per list per call; nothing while paused. A frame the main loop missed plays late on the next call |
| `AudioPlaySound` | `a` = sound ID | Plays entry `a` of the song's sound table. `SOUND_NONE` ($FF) plays the built-in off sound (noise "clunk") |
| `AudioPlaySE` | `a` = `SE_*` (`core.inc`) | Plays a menu sound (see below). From the main loop, also from banked code; nothing while paused |
| `AudioPause` / `AudioResume` | — | Freeze/continue music and clock (for the pause menu) |

Exported RAM: `wSongFrame` (dw) — **the song clock**. `AudioStartSong` sets
it to $FFFF, so the first `AudioUpdate` makes it 0. Every channel waits
`lead + 1` updates, so the music's frame 0 plays at song frame `lead`
(`AudioStartMusic`: the clock starts at `lead - 1` and the channels on the
first update). After each VBlank, `wSongFrame` is the song frame now
playing; the playfield treats it as "now" and judges against it, never
against `hFrameCounter`. `wAudioPlaying` (db). `wAutoChart` (dw): the
preview autoplay's next chart event, 0 = off (always 0 in play).
`wAutoNotes` (dw): the next auto note of the chart playing (play and
preview), 0 = none left. `wSEActive` (db): non-zero while a menu sound plays.

Also exported: `wAudioPaused` (db). Test hooks (audio WRAM):
`wAudioDebugSound` + `wAudioDebugRequest` (play a sound), `wAudioDebugCmd`
(1 pause, 2 resume, 3 stop), `wAudioTrigCount[4]`, `wAudioPeriod[4]`.

**Driver rules that song data must respect** (enforced by songc):

- At most **16 commands per channel in one frame**: never more than 16
  commands in a row without a timed one (`note`, `rest`, `tie`, `noise_hit`).
  Beyond that the channel waits a frame and runs 1 frame late from then on.
- Pitches mean the same on every channel; the wave channel plays the written
  pitch (the driver's period table has 84 entries for that).
- Player sounds use the channel's current music pan. A channel panned to 0
  makes its keysounds silent.
- Loop counts are the number of times the body plays.

**Player sound priority:** a sound from `AudioPlaySound` takes over its
channel for its length. The music keeps running on that channel in the
background (its timing never stops) but does not write that channel's
registers until the player sound ends; then the next music note on the
channel plays normally. A new player sound on the same channel replaces the
old one. Auto notes and the preview's note sounds are player sounds too.

**Menu sounds:** the front end's sound effects are built into the driver
(`AudioMenuSounds`), so they don't need a song. `SE_MOVE`: the cursor moves.
`SE_CHANGE`: an option's value, the difficulty or the album changes (no sound
if it doesn't). `SE_CONFIRM` and `SE_BACK`: the player goes on or back. The
pause menu and the calibration's taps have none.

- Each one is a single note on pulse 1, at most `SE_MAX_FRAMES` long, shaped by
  the sweep and the envelope: the hardware ends it, also while a screen loads
  and `AudioUpdate` doesn't run.
- It takes its channel like a player sound, and a player sound on pulse 1
  replaces it.
- It plays on through `AudioStopSong`, so it can be played right before a
  screen change. A screen that stops the preview does that first: with no song
  playing, the sound is centered whatever the song's panning was.
- A song that starts keeps it only if it ends before the music's first frame
  (in the lead-in), else cuts it. The song select's first preview waits for it.

## Playfield API (`src/play/`)

| Routine | In | Notes |
|---------|----|-------|
| `PlayfieldInit` | — | LCD is off. Load tiles, maps, palettes; set up LCDC, window, STAT; turn the LCD on |
| `PlayfieldStartSong` | `hl` = song header | Reads the chart of `wPlayDiff` (`SongChart`); resets score/combo/keysound table |
| `PlayfieldVBlank` | — | VRAM, OAM and scroll register updates only. Short |
| `PlayfieldUpdate` | — | Once per frame: read joypad, judge, keysounds, prepare next VBlank's updates |
| `PlayfieldStat` | — | STAT handler (LYC split); preserves registers; ends with `reti` |

The playfield owns the joypad (`hJoyHeld::`, `hJoyPressed::` in the `PAD_*`
layout), LCDC/STAT/SCX/SCY/WX/WY/LYC, palettes, VRAM and OAM.

## Play screen: what the scene module gets

The playfield gives the scene a part of the right panel and some resources:

- **Box:** window map `$9C00` rows 2–8, columns 0–8 (72×56 px at panel
  x 0–71, y 16–71). The scene sets those 63 map entries and attributes in
  `SceneInit` and draws the box frame itself. The playfield must not write
  there.
- **Tiles:** VRAM bank 1 tiles 216–255 (40 tiles, usable by BG/window and
  sprites). Use sprites for anything that moves (mascot, emotes, equalizer).
- **Palettes:** BG palette 4 (`PAL_SCENE`) and OBJ palettes 0–5 (the
  pause menu dims BG palettes 0–3 and 5–7 only). The
  playfield keeps BG palettes 0–3 and 5–7 and OBJ palettes 6–7.
- **LCDC:** the playfield keeps sprites on (8×8) in both of its LCDC values.
- **Sprites per line:** the playfield's slots 32–39 are its key beams, up to
  8 sprites on lines 119–126 (x 0–87). Scene sprites on those lines would
  share the 10-per-line limit with them; the scene keeps to its box
  (lines 16–71).
- **Time:** `SceneVBlank` ≤ 1 scanline (a few tile writes at most);
  `SceneUpdate` ≤ 15 scanlines average, a song's update hook included.
  `PlayfieldVBlank` and the OAM DMA leave `SceneVBlank` starting at
  lines 146-150.

## Scene API (`src/scene/`)

| Routine | In | Notes |
|---------|----|-------|
| `SceneInit` | `hl` = song header | LCD off: load the built-in scene tiles, palettes and box map, then the song's scene definition (`SONGHDR_SCENE_DEF`, 0 = none) and its init hook |
| `SceneStartSong` | `hl` = song header | Reads `SONGHDR_SCENE` (0 = default scene only) and `SONGHDR_LEAD`; resets the script |
| `SceneUpdate` | — | Main loop: run the script against `wSongFrame`, animate the default components that are shown (mascot bounces on the beat: BPM from the header), call the song's update hook, draw the components' sprites |
| `SceneVBlank` | — | VBlank: the box palette, at most `SCENE_VBL_OBJPALS` (1) OBJ palette, `SCENE_VBL_TILES` (4) queued tiles (GDMA from the song's bank), `SCENE_VBL_CELLS` (8) queued box cells, the skyline windows |
| `SceneResume` | `hl` = script address | Jumped to by `scene_resume` at the end of `scene_asm` code |

Scene script rules (as implemented):

- Waits are absolute frames counted from a **time base**, which is the start
  of the music (song frame `SONGHDR_LEAD`, the lead-in) unless the script
  sets it: `scene_rebase` (in `src/scene/scene.inc`) sets the base to the
  current beat (never earlier than the music's start), so a `scene_jump` loop
  can repeat its waits. The beat (mascot bounce, equalizer, windows) also
  counts from the music's start and keeps going through the lead-in.
- The script itself starts at song frame 0, so `scene_default` shows the
  scene during the lead-in. Code that reads `wSongFrame` directly adds
  `SONG_LEAD` (set by `song_begin`) to music frames.
- A song with a script shows only the box background until `scene_default`;
  `scene_default` also resets colors and clears any emote.
- The interpreter stops at a wait that isn't due, at `scene_end`, or after 31
  commands in one frame (a loop without a wait can't hang the game).
- Helpers for song code (`src/scene/scene.inc`): `SceneSetBGColor`,
  `SceneSetOBJColor`, `wSceneMascotPal`, `SceneBaseAtBeat`, `SceneQueueTiles`,
  `SceneQueueCell`, `SceneDrawMetasprite`, `SceneHideSlots`, `SceneRand`;
  state: `wSceneFrame`, `wSceneDelta`, `wScenePhase`, `wSceneShow`,
  `wSceneUser` (128 bytes for the song).
- **Per-song scenes** (scene definitions, hooks, art): see
  [custom-scenes.md](custom-scenes.md). The default components (mascot,
  equalizer, stars, windows) can each be turned off (`scene_def_show`,
  `scene_show`); a component writes only its own OAM slots while it is shown.
- The panel has no left border line; the box's frame is drawn by the scene.

The script format is in `song.inc` (`scene_default`, `scene_wait_frame`,
`scene_wait_beat`, `scene_emote`, `scene_asm`/`scene_resume`, `scene_jump`,
`scene_end`, `scene_call`, `scene_set`, `scene_tiles`, `scene_show`). The playfield may tell the scene about hits by calling nothing:
the scene reads `wLastJudgment`/`wCombo`/`hJoyPressed` if it wants them.

## Save API (`src/save/`, ROM0)

Cartridge: MBC5 + 8 KiB battery RAM (`rRAMG`, `_SRAM` in `core.inc`). Keep
SRAM disabled except while reading/writing it.

| Routine | In / out | Notes |
|---------|----------|-------|
| `SaveInit` | — | Boot: check the save (magic, version, checksum), reset it if bad, load settings into `wSettingOffset` / `wSettingSpeed` and the chosen difficulty into `wDifficulty` |
| `SaveReadRecord` | a = SongList index, c = difficulty → `wSaveRecord` | Best result on that chart (rank $FF = never played). Charts are identified by their song's header (title + BPM + length) and the difficulty, not by index |
| `SaveWriteResult` | a = SongList index, c = difficulty, `wSaveRecord` = the result just played | Keeps the best score / best rank, ORs the flags, plays + 1; stores `wDifficulty` |
| `SaveWriteSettings` | — | Stores `wSettingOffset` and `wSettingSpeed` |

`wSaveRecord` layout: `SAVEREC_*` in `core.inc` (score BCD, rank, flags
cleared/full combo, plays). `SaveWriteResult` leaves `wSaveRecord` unchanged.
The record calls take 1–2 ms: call them from Init/Update, never from VBlank.

As implemented:

- **SRAM map:** two copies of one 786-byte block, A at `$A000` (live) and B
  at `$A400` (backup): "RSAV", version, offset, speed, the chosen difficulty
  + 1 (0 = NORMAL), a write clock, a
  commit counter, 64 song slots (ID, record, stamp), then a 16-bit checksum.
  A write updates A (checksum last), then copies A over B. At boot a valid A
  is copied over B; a bad A is restored from a valid B; if both are bad, a
  fresh save is written.
- **Song ID:** CRC-16/CCITT (init $FFFF) over the header's title, BPM and
  length, then the difficulty byte (`DIFF_*`) for an EASY or HARD chart
  (`binascii.crc_hqx(data, 0xFFFF)` in Python); 0 becomes 1. So each chart
  has its own record, and a NORMAL chart's ID is the song's alone. A song
  whose length changes gets a new ID, so its earlier record isn't found.
- **Full table:** a new song takes the first empty slot, otherwise the slot
  written longest ago.
- **Settings out of range** (offset beyond ±20, speed outside 1–9) become the
  defaults, both when stored and when loaded.
- Test exports: `wSaveStatus` (0 A fine, 1 restored from B, 2 fresh),
  `wSaveCommits`.

**Settings used by the playfield** (read at `PlayfieldStartSong`):

- `wSettingOffset` (signed frames, −20…+20): positive = the player's input
  and the picture are late relative to the audio. The playfield judges and
  draws against `wSongFrame − wSettingOffset`. Auto notes are audio: they
  play at their frame on `wSongFrame`, not moved by the offset.
- `wSettingSpeed` (1–9, 5 = default 1.25 px/frame): scroll speed. Curve
  (px/frame): 0.75, 0.875, 1, 1.125, 1.25, 1.4375, 1.625, 1.8125, 2.
- With an offset, the song ends at length + max(offset, 0) so the last notes
  can still be judged.

## Menu API (`src/menu/`)

| Routine | Notes |
|---------|-------|
| `MenuInit` / `MenuUpdate` / `MenuVBlank` | Song select. Lists `SongMenu` (`db count`, then `db SongList index` per song; test songs are left out) with title, BPM, the level of the chart each song plays for `wDifficulty` (a star in the difficulty's color, EASY green, NORMAL gold, HARD pink, and 1-10; none for level 0), length (`SongReadHeader`) and the best result on the selected song's chart (`SaveReadRecord`; rank $FF or plays 0 = never played, shown as NEW). Row 3: the selected song's difficulty tabs (the chart it plays in its color, its other charts dim, missing ones left out). A plays (`GoToPlay`), Select sets `wDifficulty` to the selected song's next chart (EASY → NORMAL → HARD → EASY; nothing with one chart), B goes to the title. The list is one entry of `SongAlbums` (`wMenuAlbum`, kept across screens, cleared at boot; `wMenuList` → its song list): Left/Right pick the previous/next one, wrapping, keeping the selected song when the new list has it. Row 4 shows the entry's label over the separator when there is more than ALL SONGS |
| (preview) | Song select plays the highlighted song as a preview, so a song bank is mapped and the song clock runs in `STATE_MENU` too. Test hooks: `wMenuDebug` (1 = results, 2 = reload), `wMenuDebugCount` (repeat the list to N entries), `wMenuDebugAll` (list every song of `SongList`, test songs too, cursor on `wCurrentSong`, albums from `SongAlbumsAll`) |
| `ResultsInit` / `ResultsUpdate` / `ResultsVBlank` | Results for `wCurrentSong` on the chart `wPlayDiff` (its difficulty and level under the title) from the playfield's labels: `wScore`, `wJudgeCounts`, `wMaxCombo`, `wHoldsCompleted`. Saves the result (`SaveWriteResult`): **cleared** = rank C or better (accuracy ≥ 50 %), **full combo** = notes judged and no Bad/Miss (also sets cleared). Shows NEW RECORD when the score beats the old best. A → song select, B → retry |
| `TitleInit` / `TitleUpdate` / `TitleVBlank` | Title screen at boot: PLAY → song select, OPTIONS → options. The mascot hops at 120 BPM in front of the scene's equalizer, 20 bars wide (BG tiles in rows 7–9, through the row buffer; heights in `wTitleEq`). Nothing plays here, so a step pattern and the cursor's moves lift the bars. They borrow BG palettes 3, 5 and 7, which the other screens load again |
| `OptionsInit` / `OptionsUpdate` / `OptionsVBlank` | Offset (with a calibration test: clicks every 40 frames, 4 count-in, 8 taps, rounded average) and scroll speed; saved with `SaveWriteSettings` when leaving |
| (test hooks) | `wFrontDebugRecord` + `wFrontDebugRecordData` (fake record), `wSettingsSaves`, `wResultSaves`, `wResultSavedSong`, `wResultSavedRecord`, `wCalState`, `wCalResult`, `wTitleCursor`, `wOptionsCursor`, `wNewRecord` |

## Play rules (playfield)

- **Song end:** when `wSongFrame` reaches the header's length → `GoToResults`.
  songc songs end 2 s (`tail_frames`) after their last event.
- **Lead-in:** songc songs start with 2 s of silence (`SONGHDR_LEAD` = 119
  frames): the clock runs from 0, the notes scroll in, and the first note and
  the music come at frame 119 or later. The bar lines (solid) and beat lines
  (dotted) follow the song's meter map and continue back through the lead-in
  in its first meter. They are `wEighthStep` pixels per 8th from beat 0 (frame
  `lead`) on, by the meter map's exact tempo if it has one, else by the
  header's BPM.
- **Auto-pause:** the timer starts at the first miss after the last new
  press; after 1 s (`AUTO_PAUSE` = 60 frames) with no new press, and once at
  least 2 notes have been missed since that press (`AUTO_PAUSE_MISSES`), call
  `AudioPause` and show the pause menu (Continue, Retry, Quit). So a player
  who stops playing gets the menu 1 s after the first missed note (or at the
  second miss, if the notes are more than 1 s apart), while one miss followed
  by a rest, or a long rest followed by one miss, does not pause. Any new
  press (even a wrong one) resets the timer and the miss count. Continue → 40-frame count-in, then `AudioResume`; Retry →
  `GoToPlay(wCurrentSong)`; Quit → `GoToSongSelect`. Test hooks:
  `wPlayDebugPause` (open the menu), `wPauseState`, `wPauseCursor`, `wPauses`.
- **Counters (playfield exports):** `wJudgeCounts` (4 × dw: Great, Good,
  Bad, Miss), `wHoldsCompleted` (dw), `wMaxCombo` (dw), `wCombo` (dw),
  `wScore` (4-byte BCD).
- **Combo display:** hidden while the combo is 0.
- **Each lane is judged on its own:** a button note draws only its button
  lane and is hit by its button whatever the D-pad state (`PressButton`: a
  note with the exact combo first, then the earliest pending note of that
  button inside the window). The D-pad part of a combination note is a
  separate D-pad tap on the same frame (songc writes it; hand-written charts
  write it themselves), judged on its own: LEFT+B is `chart_note f,
  PAD_LEFT` + `chart_note f, PAD_LEFT | PAD_B`, so B alone costs only the
  tap's Miss and Left alone only the B note's.
- **Keysound defaults:** at song start every button combo's entry is its
  first note's sound (`SOUND_NONE` if it has none); every D-pad tap entry is
  its first note's sound or `SOUND_SILENT`. The D-pad is a shifter: alone it
  is silent unless the song assigns a sound.
- **Long notes** can be any one direction (Up, Down, Left, Right) or any one
  button (Select, Start, B, A). Hitting the head starts the hold (a button
  hold's head is hit by its button whatever the D-pad state, like a button
  note: `PressButton`); then, with its **key** being the direction of a D-pad
  hold and the button of a button hold:
  - It **completes at its end frame**, whether or not it is still held
    (+1 combo, `SCORE_HOLD`, `wHoldsCompleted`).
  - **Early release / dropouts:** it breaks (Miss) only when its key
    has been released for more than `HOLD_DROPOUT` = 4 frames in a row and
    that release began more than `HOLD_EARLY` = 10 frames before the end. So
    letting go in the last 10 frames is fine, and so is a dropout of up to 4
    frames anywhere (the break is judged on the 5th released frame).
  - **Pressing the key again** while its hold is still going (after a
    dropout or an early release) resumes the hold: it is not a new press, so
    it plays nothing and judges nothing, unless a new note or hold head of
    that key is inside its window (then that note is hit: `ResumeHolds`,
    `ResumeButton`).
  - Button holds are drawn in their lane (8-px body, the lane's palette,
    the same cap and three styles as D-pad holds; `DrawBody`), never as
    diagonal arrows or rails.
  - **A missed or broken hold** (head not hit, or broken) is one Miss; the
    button notes on it are judged on their own, like all button notes.
- **Screen bottom:** the lanes scroll on lines 0–126 (note bottoms land on
  line 126), the judgment line is line 127 and the input icons are lines
  128–143 (LYC split at line 126). No receptor row.
- **Held lanes light up:** the strip's icon tiles are swapped for held
  versions when `hJoyHeld` changes (22 map bytes in VBlank), and key beams
  (2 sprites per lane in OAM slots 32–39, BG-priority so notes stay on top)
  glow on lines 119–126, fading over 4 frames after a release. 8 slots = 4
  beams; hidden while paused. OBJ palette 6 normally, 7 (yellow) while the
  lane's last press hit a note with a Great (`wBeamGreat`: PAD_* keys, the
  D-pad lane as all 4 directions; a new press that does not resume a hold
  clears its lane, a hit sets or clears it).
- **Title row:** window row 1. Columns 0–7: the title (`SONGHDR_TITLE`, 16
  characters of 4 px, ASCII 32–95, anything else blank). Column 8: a badge
  with the level of the chart `wPlayDiff` (E, N or H if it is 0) in palette
  `PAL_LR`, `PAL_UP` or `PAL_A` (EASY, NORMAL, HARD), so the pause menu dims
  it. `LoadTitle` draws it
  while the LCD is off, at the end of `LoadPanelMaps`; nothing writes it
  during play. Its tiles are 253–255 of VRAM bank 0 and 210–215 of bank 1, so
  no tile the playfield can use is free any more.
- **Judgment word:** window row 12, shown on lines 100–107, halfway between
  the combo and the counters. The STAT handler moves the window off-screen
  (`WX`) for lines 96–99 and 108–111 (LYC 95, 99, 107, 111, then 126 for the
  strip), which moves the rest of the window down 4 lines each time. Only the
  blank columns 11–31 of map `$9800` show in the gaps. So nothing else may use
  LYC, WX or LCDC during play, or keep interrupts off around those lines.
- **Judgment counters:** window rows 13–16 (lines 112–143: Great, Good, Bad, Miss): the
  judgment word's tiles and palette in columns 0–5 (panel map), the count
  in columns 6–8 (score digit tiles, up to 999). `HudBuild` redraws at most
  one row per frame: the first one whose `wJudgeCounts` entry differs from
  what it shows (3 map bytes in VBlank).

## Data formats

The encoding is defined by the macros in **`src/include/song.inc`** (the single
source of truth). Hand-written songs and songc output both use those macros.

- **Song bank:** one ROMX bank per song, header at `$4000`
  (`song_begin Name, "TITLE", bpm, audio, chart, sounds, scene, length_frames[, lead[, scene_def[, level]]]`),
  format version 7: `SONGHDR_SIZEOF` = 51 bytes, the last ones `SONGHDR_LEAD`
  (db), `SONGHDR_SCENE_DEF` (dw, 0 = no scene definition), the chart
  table `SONGHDR_CHARTS` and the auto note lists `SONGHDR_AUTOS`.
  `SONGHDR_METERS` (offset 25) is the meter map. A song with a
  level but no scene definition passes 0 for `scene_def`.
- **Meters:** `SONGHDR_METERS` points to the song's meter map, 0
  = 4/4 throughout (songc writes none then, unless the BPM is a fraction). It only places the playfield's
  bar and beat lines. Declared before `song_begin` with `song_meters label`:
  `meter_map pickup` (`db`: 8ths from beat 0 to the first bar line; then the
  exact tempo, `METERMAP_TEMPO` and `METERMAP_STEP`, 0 = none), then one
  `meter bars, 8ths, ...` per section: `db bars` (1-127; 0 = to the end: the
  last one, and only it), `db` the 8ths from each line of a bar to the next
  (1-255 each), `db 0`. songc: `Song(meter=..., pickup=...)`, `song.meter`.
- **Exact tempo:** the header's BPM is rounded. A song whose BPM isn't a whole
  number has a meter map and declares `song_tempo` before `song_begin`: the
  frames per 8th * 65536 (`dl`; the lines, `scene_wait_beat`) and the beats
  per frame * 2^24 (3 bytes; the scene's beat, `wSceneStep`). songc does it.
- **Difficulties:** up to three charts, `DIFF_EASY`, `DIFF_NORMAL`,
  `DIFF_HARD` (0-2), sharing the song's music, sounds and scene. The chart
  table has one `CHARTENT_SIZE` (3) byte entry per difficulty in that
  order: level (db, 1-10, 0 = none shown) and chart (dw, 0 = the song has no
  such chart). `song_begin`'s `chart` and `level` are the NORMAL chart (0 =
  none); EASY and HARD are declared **before** `song_begin` with
  `song_chart EASY|HARD, level, label`. Any chart may be missing but not
  all. songc: `Song(level=...)` and `song.chart` for NORMAL,
  `song.chart_for("easy"|"hard", level=...)` for the others.
- **Auto notes:** each chart may have an auto note list: the
  notes of the song's player parts that the chart leaves out, which the
  game plays by itself (game-design.md, "Auto notes"). songc picks each
  one's sound (the voice/transpose of the `from_track` call that left it
  out, else the part's own instrument and pitch: tools/songc/README.md,
  "Auto notes"); the engine just plays the sound ID. `SONGHDR_AUTOS`
  holds `NUM_DIFFS` pointers (EASY, NORMAL, HARD; 0 = none), declared
  before `song_begin` with `song_autos EASY|NORMAL|HARD, label`. A list is
  `chart_auto frame, sound` events (`dw frame, db CHART_AUTO, db sound`,
  4 bytes) sorted by frame, ending with `chart_end`; song frames, like the
  chart. Only the audio driver reads it (`AudioAutoUpdate`): the playfield
  never sees auto notes, so they are not drawn or judged and count for
  nothing (score, combo, notes, auto-pause). `chart_auto` never appears
  inside a chart.
- **Album:** `song_album "NAME"` (anywhere in the song's file, at most once;
  songc: `Song(album=...)`) puts the song in an album: 1-16 characters of
  the menu font ($20-$5F, without `"` and `\`). It adds nothing to the song
  bank: `tools/gen_song_list.py` reads the line and generates, next to
  `SongList` and `SongMenu`, `SongAll` (every song, `SongMenu`'s format),
  `SongAlbums` (`db count`, then `dw label, dw list` per entry: ALL SONGS
  = `SongMenu`, then each album with its menu songs, the albums sorted by
  name) and `SongAlbumsAll` (the same over `SongAll`, test songs
  too). A label is `db column`, then the text for the song select's album
  row, 0-terminated (`" < NAME > "`, centered, ending before
  `MENU_ARROW_COL`).
- **Song frames and music frames:** the song clock (`wSongFrame`) counts
  from 0 at song start. The music starts `lead` frames later (`SONGHDR_LEAD`,
  0–254, default 0 for hand-written songs; songc writes 119 = 2 s). Chart
  frames and the length are **song frames** (songc adds the lead to every
  chart event); audio streams and scene waits are **music frames** (the
  driver delays every channel by the lead, the scene counts from it).
  Every `songs/*.asm` file and every generated `build/songs/*.asm` file is one
  complete song. The build lists them all in `SongList` (`db count`, then
  `db bank` + `dw header` per song), sorted by title in character order, test
  songs last. So `song_begin`'s title must be a string on its line. The game boots into the title screen.
- **Pitches:** `C_2` = 0 … `B_7` = 71.
- **Audio:** `audio_header ch1, ch2, ch3, ch4`, then one bytecode stream per
  channel (`note`, `rest`, `tie`, `duty_env`, `wave_inst`, `noise_hit`,
  `envelope`, `pan`, `loop_begin`/`loop_end`, `jump_pat`, `call_pat`/`ret_pat`,
  `sweep`, `end_channel`). Lengths are in frames, 1–255.
- **Sound table:** 8-byte entries (`sound channel, pitch_or_nr43, frames,
  duty_or_wavevol, env, wave_ptr`); the sound ID is the index (0–253).
  `SOUND_NONE` ($FF) = off sound, `SOUND_SILENT` ($FE) = nothing.
- **Chart:** events sorted by frame: `chart_note`, `chart_hold`,
  `chart_keysound`, `chart_end`. Combo bytes use the `PAD_*` layout.
  - `chart_note` has 0 or 1 button bit. 0 buttons = D-pad tap, stored as
    written. For button notes the D-pad bits are the **full D-pad state
    required at the press**, including a direction held for an active hold:
    a Left+B note during a Down hold is `PAD_DOWN | PAD_LEFT | PAD_B` (songc
    adds the held direction) and indexes the keysound table the same way.
    The playfield prefers a note with the exact combo, then any note of
    that button: the D-pad bits pick the note and its sound, they are not
    judged. The D-pad part of a combination note is a D-pad tap of its
    own on the same frame (songc adds it, silent, for the directions no
    hold holds and no tap at that frame has).
  - Chords are several events with the same frame.
  - `chart_hold` is a long note: a D-pad one in any one direction, or a
    button one (one button bit, and like `chart_note` the D-pad bits are
    the full D-pad state required at the head press, which index its
    keysound entry; songc writes the D-pad part of a combination hold as a
    tap of its own). Its key is held from the start frame up to, **not
    including**, the end frame; a note on the end frame does not include
    the hold direction. A button has no note while its hold is held, and
    holds of one button don't overlap (songc checks both).
  - Up+Down and Left+Right never appear together.

## Timing

- Frame rate 59.7275 Hz. songc converts beats to frames by rounding each
  event's **absolute** time (`round(seconds * 59.7275)`) and deriving lengths
  from differences, so there is no drift.
- songc songs: song frame of beat B = `lead + round(B * 60 / BPM * 59.7275)`
  with `lead` = round(2 * 59.7275) = 119; length = last event + 119 (tail).
  The `wSettingOffset` range (±20 frames) fits inside the lead-in.
- Judgment uses whole frames on `wSongFrame`: Great ±2, Good ±5, Bad ±8
  (`WIN_GREAT`, `WIN_GOOD`, `WIN_BAD` in `src/play/playfield.asm`).

## Keysounds (playfield logic, audio playback)

A press = (D-pad state at that moment, button), or a D-pad tap on its own.

1. If a chart note with that exact combo is inside the judgment window:
   play the note's sound, judge it as a hit, remove it.
2. Otherwise, for a button press: the earliest note of that button inside
   the window, whatever its D-pad bits (each lane is judged on its own).
   The note found plays its own sound.
3. Otherwise: play the keysound table entry for the combo as pressed (default
   `SOUND_NONE` = off sound) and count no hit.

Pressing a hold's key (direction or button) again while that hold is still
going plays nothing (it resumes the hold) unless it hits a new note.

After a note is hit or missed, its combo's table entry becomes the sound of the
**next** note with the same combo (looked up from the chart). `chart_keysound`
events set an entry explicitly at their frame.

## Tests

- Test hook (core): write `state + 1` to `wDebugGoTo` to switch screens
  (`emu.go_to(STATE_X)`); the `emu` fixture boots and goes to song select.
- Test hook (core): write `song index + 1` to `wDebugStartSong` and the main
  loop calls `GoToPlay` (`emu.start_song("Name")` in the harness; it waits
  until `wSongStarts` changes, i.e. the song has started). The game boots into
  the title screen; the harness's `emu` fixture waits 120 frames for boot, then
  goes to song select. Modules may
  add their own debug mailboxes in their own WRAM for tests.

- `make test` builds the ROM and runs `pytest` with PyBoy (see
  `tests/conftest.py`: `emu.run(frames)`, `emu.read16("wSongFrame")`,
  `emu.press("A")`, `emu.screen()`, `emu.sound()`).
- `tests/conftest.py` builds the ROM before the tests are collected, also when
  `pytest` is run directly.
- Tests run in parallel, in any order: no two tests write the same file in
  `build/`.
- The tools' tests (`tools/tests/`) are separate: see
  [development.md](development.md#commands).
- Python and PyBoy live in the main checkout's `.venv`; the Makefile finds it
  from worktrees too.
- Keep tests deterministic: drive time with `emu.run(n)` and check memory,
  I/O registers, screen pixels or sound samples.
