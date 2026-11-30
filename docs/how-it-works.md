# How it works

A short tour of the engine. [engine-contract.md](engine-contract.md) has the
details, and [game-design.md](game-design.md) the rules of the game.

## From a score to the ROM

```
songs/foo.py ──(tools/songc)──▶ build/songs/foo.asm ─┐
songs/scenes/foo.asm (scene, INCLUDEd by the song) ──┤
songs/foo.asm (hand-written songs) ──────────────────┼─ rgbasm / rgblink / rgbfix ─▶ ROM
src/**/*.asm (engine) ───────────────────────────────┘
```

1. **One source per song.** A Python score describes the notes once. The
   compiler outputs both:
   - the **audio stream**: bytecode for the sound driver (pulse 1/2, wave,
     noise), and
   - the **chart**: the notes the player must hit, stored as absolute frame
     timestamps.

   Because both come from the same source they cannot drift apart.

2. **Timing is worked out on the PC.** BPM rarely converts to a whole number of
   frames (VBlank ≈ 59.73 Hz), so the compiler computes exact frame times. The
   GB only compares timestamps against its frame counter, so nothing drifts at
   run time.

3. **Songs are relocatable bank images.** The compiler writes `.asm` instead of
   a raw `.bin`, so the linker places each song in its own bank and resolves
   its pointers. That's what allows assembly inside songs.

4. **Scenes with an assembly escape.** Every song gets the shared default
   animation. A song can add a scene script: RGBDS macros timed to the music
   (`scene_wait_beat`, `scene_emote`, …). `scene_asm` drops into raw assembly
   and `scene_resume` returns to the script
   ([game design](game-design.md#animation-and-song-scenes)). A song can also
   bring a **custom scene**: its own art (PNGs), palettes and animation code in
   its own bank ([custom-scenes.md](custom-scenes.md)).

`tools/gen_song_list.py` writes the table of every song's bank and header that
the menu lists.

## Song bank layout

A song must fit in one 16 KiB bank; songc refuses a longer one. Every bank
starts with this header at `$4000` (format version 7). The macros in
[`src/include/song.inc`](../src/include/song.inc) are the reference.

| Offset | Field | Size | Description |
|--------|-------|------|-------------|
| 0 | magic | 4 | `"RSNG"`; identifies a song bank |
| 4 | version | 1 | format version |
| 5 | title | 16 | uppercase ASCII, 0-padded |
| 21 | bpm | 2 | display BPM (timing itself is precomputed) |
| 23 | audio | 2 | pointer to the audio header |
| 25 | meters | 2 | pointer to the meter map (bar and beat lines), or `0` for 4/4 throughout |
| 27 | sounds | 2 | pointer to the sound table |
| 29 | scene | 2 | pointer to the scene script, or `0` for the default scene |
| 31 | length | 2 | song length in frames (lead-in + music + tail) |
| 33 | lead | 1 | lead-in: frames before the music starts (2 s in songc songs) |
| 34 | scene_def | 2 | pointer to the scene definition (custom scene), or `0` |
| 36 | charts | 9 | EASY, NORMAL, HARD: level (1 byte, 1-10, `0` = none shown) and chart pointer (2, `0` = no such chart) each |
| 45 | autos | 6 | EASY, NORMAL, HARD: pointer to the chart's auto notes (the part notes it leaves out, played by the game), or `0` |

## Design notes

- **Timebase:** the VBlank handler counts frames, and all chart timestamps are
  measured in them.
- **Input and judgment:** the joypad is read once per frame (~16.7 ms), so
  judgment windows are whole frames: Great ±2, Good ±5, Bad ±8.
- **Latency:** real hardware, emulators and screens add different amounts, so
  the player can set an offset, with a calibration test in the options.
- **CPU budget:** the CPU runs in the GBC's double-speed mode.
- **Notes are background tiles, not sprites:** the hardware shows at most 10
  sprites per line, and a chord across the lanes would use all of them
  ([game design](game-design.md#how-this-fits-the-hardware)).
- **Sound driver:** written from scratch for this project.
