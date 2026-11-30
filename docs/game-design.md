# Game design: Twinote Rhythm

Status: **playable**. The screenshots below are from the ROM itself
([`screens/`](screens/), taken by `tools/make_screenshots.py`).

| Play | Song scene event | Auto-pause menu |
|------|------------------|-----------------|
| ![Play screen](screens/play.png) | ![Scene event: the mascot's heart emote](screens/scene.png) | ![Pause menu](screens/pause.png) |

## Core idea

The left thumb shapes the sound and the right thumb plays it.

- **One D-pad lane** on the left. What the directions do to the music is up
  to each song (for example: octave shift, voice change).
- **Four button lanes** next to it, beatmania style: `SELECT`, `START`, `B`,
  `A`, in the same left-to-right order as the buttons on the console.
- **The player plays the melody.** Button notes trigger the lead melody. The
  GB plays bass, wave and drums on its own.

## Screen layout (160×144)

| Region            | Pixels (x, y)              | Contents |
|-------------------|----------------------------|----------|
| D-pad lane        | x 6–21, y 0–126            | Arrow notes for all four directions |
| Button lanes      | x 24–87 (16 px each), y 0–126 | `SEL` `STA` `B` `A` |
| Key beams         | each lane, y 119–126       | Glow above the judgment line while the lane's input is held; yellow after a Great |
| Judgment line     | y 127                      | Notes are hit when their bottom row reaches y 126, right above it |
| Bottom strip      | x 0–87, y 128–143          | An icon for each lane's input, right under the judgment line |
| Right panel       | x 88–159, y 0–143          | Score, song title + level, animation box, combo + judgment; y 112–143: Great / Good / Bad / Miss counts |

There is no receptor row: the input icons sit right under the judgment line,
so the lanes are 127 px tall (about 101 frames of reading time at the
default speed).

**A held input lights its lane:** its icon turns brighter (the buttons look
pressed, the D-pad cross lights the held arms), a glow line appears under
the judgment line, and a key beam (a soft 8-px glow, like beatmania's)
rises from the line. The D-pad lane lights for any direction. Notes, hold
bodies and beat lines stay drawn on top of the beam. After a release the
beam fades out over 4 frames. When a press hits a note with a Great, its
lane's beam is yellow instead (until that lane's next press), so a Great can
be seen right at the lane; other judgments and presses without a note keep
the normal blue beam.

**Title and level:** the line under the score shows the song's title in a
4-px-wide font, and a badge with the level of the chart being played in its
difficulty's color (EASY green, NORMAL amber, HARD pink). A chart without a
level shows E, N or H instead. A title has at most 16 characters, which just
fit, so it never scrolls. The line is drawn once, when the song starts: it
takes no time during play.

**Judgment counters:** the bottom of the right panel (y 112–143) counts the
Greats, Goods, Bads and Misses of the song so far, one row each: the
judgment's word (the same tiles and colors as the judgment that pops up
above it), then the count (up to 999).

At the default speed the notes scroll 1.25 px per frame: an 8th note at
120 BPM is about 19 px, so between 6 and 7 of them are visible. The options
have a scroll speed setting.

## Notes

### D-pad lane

- All four directions share one 16-px lane. The arrow shows the direction.
- **Shapes read without color.** A tap is a silhouette: the whole note is
  the arrow, one sharp triangle with a dark outline, so its outline alone
  shows the direction even when the colors of another direction are shown
  in the same 8×8 tile (a tile has one palette). ↑/↓ are 10×8 px in the
  middle of the lane; ←/→ are 6×8 px, lying on their side, **against their
  own side's edge of the lane** (← at the left edge, → at the right edge).
- **Diagonals** (e.g. ↑+←) are one 8×8 arrow with a shaft pointing to that
  corner, **against the edge of its ←/→ side** (↖ ↙ at the left edge, ↗ ↘
  at the right edge), **in the ↑/↓ color** (↖ ↗ amber, ↙ ↘ cyan): the
  color tells up from down, like the ↑/↓ taps, and the side tells left from
  right, like the ←/→ taps. A diagonal tap uses it, and so does the head of
  a long note that starts while a perpendicular one is held (from there
  both are held), or two long notes that start together.
- **Long notes ("chevron rail"):** the head is the tap shape, then a 1-px gap,
  then an 8-px body with a direction chevron every 8 px (^ v < >) that
  scrolls with the note, and a T-bar cap wider than the body at the far end.
  ←/→ long notes are a narrow 6-px rail against their own side's edge (with
  a flat end), like their taps.
  The body changes look with its state: **not hit yet** main color with pale
  chevrons, **held** pale (bright) with main-color chevrons, **missed or
  broken** (and once done) a dark bar with the chevrons cut out.
- **Two long notes at once** (one vertical and one horizontal, e.g. → starting
  during ↑): where they overlap, the ↑/↓ one also becomes a narrow rail, on
  the side the ←/→ one leaves free, and the overlap starts with a diagonal
  arrow. Each rail lies in its own 8×8 tile columns, so each keeps its own
  color (only the rows next to a head take the head's colors).
- **Every direction:** taps or long notes.
- **The D-pad is a shifter by default:** a D-pad press with no sound assigned
  is silent. A chart author can still assign sounds to D-pad presses.
- **Each lane is judged on its own.** A combination note is two notes at
  the same height: a Left+B note is a Left tap in the D-pad lane and a B
  note (or a B note on a Left long note: no tap, the long note is the Left
  part). Pressing B alone hits the B note and misses the Left tap; pressing
  Left alone hits the tap and misses the B note. A ↖+A note is a ↖ diagonal
  tap (it needs ↑ and ← together) and an A note. The same for Select and
  Start.
- **A button note is hit by its button, whatever the D-pad state:** ←+A,
  ↖+A or A alone all hit an A note. The D-pad state only decides which note
  a press goes to when several notes of that button are near: a note
  written with exactly that D-pad state first, then the earliest.
- When a tap falls inside a long note (e.g. a Left tap while holding Down),
  both are drawn in the lane, with the tap on top: the body is cleared
  under the tap and 1 px above and below it, so the tap keeps its whole
  silhouette.
- **Long notes are forgiving** (D-pad and button long notes alike): the
  hold counts as completed at its end even if it is let go up to 10 frames
  (about 1/6 s) early, and lifting the thumb for up to 4 frames anywhere
  during the hold is ignored (pressing again just carries on, silently). A long note that was missed or broken costs one
  Miss and no more: the button notes on it are judged on their own (a →+B
  note on a missed → long note is still hit by B).
- **A diagonal by mistake is fine:** the thumb often rolls onto a corner of
  the D-pad. A tap pressed as a diagonal hits the tap of either direction,
  and a long note keeps going while a perpendicular direction is also held
  (two long notes at once are judged on their own too: missing the → one
  that starts during an ↑ one costs one Miss, and the ↑ one keeps going).
- **Not supported:** Up + Down at the same time, or Left + Right at the same
  time. The chart checker rejects them. Diagonals (e.g. Down + Left) are fine.

Example mapping (First Steps uses it). It is one way to fill the
[keysound table](#keysounds-a-sound-for-every-key-combination); each song can
choose its own.

| Input | Note type | Effect |
|-------|-----------|--------|
| ↑ / ↓ | long | Shift the lead an octave up/down for as long as it's held |
| ↑ / ↓ | tap  | Play only the note under it an octave higher/lower |
| ← / → | tap  | Switch the lead voice (← pulse, → wave); the new voice stays |

### Button lanes

- Note shapes copy the buttons: **pills** for Select/Start, **round** for B/A.
- **Long notes on every button:** the head is the lane's note, then a 1-px
  gap, then an 8-px body in the lane's color with a 2-px rung every 8 px
  (it scrolls with the note) and the same T-bar cap as the D-pad's. Same
  three looks: **not hit yet** main color with pale rungs, **held** pale
  with main-color rungs, **missed or broken** (and once done) a dark bar
  with the rungs cut out. The head is hit by the button whatever the D-pad
  state; the button is then held to the end, with the same forgiving rules
  as D-pad long notes (above). A combination long note (e.g. Left+B) is a
  Left tap and a B long note, like a combination note.
- During a button's long note, the other buttons play their notes as usual
  (e.g. B notes while A is held). Pressing the held button again after
  letting go for a moment resumes the long note silently.
- Lane colors: Select/Start gray, B violet, A pink-red. D-pad colors: Up
  amber, Down cyan, Left/Right green (a diagonal arrow takes the Up/Down
  color; its side shows Left/Right).
- By convention, lower notes of a phrase go to the left lanes and higher ones
  to the right, like a keyboard. This is a guideline, not a rule.

### Chart rules (enforced by the Python tool)

- No Up + Down or Left + Right at the same time.
- Two-button chords only on neighboring buttons: `SEL+STA`, `B+A` (to be
  tuned per difficulty, since the right thumb covers all four buttons).
- Never all four buttons at once, because `A+B+SELECT+START` is the usual
  soft-reset combo. Buttons held for long notes count.
- A button has no note while its long note is held (a note on its end is
  fine), and two long notes of one button never overlap.

## Keysounds: a sound for every key combination

Like pop'n music and beatmania, **every note carries its own sound**, and the
score can give **every valid key combination its own sound** that changes as
the song plays. The level designer decides what each combination sounds like at
each moment; the octave and voice mapping above is only one example.

**Key combinations.** A press is a button (or a D-pad tap) together with the
D-pad state at that moment:

| D-pad state | × | Press | = |
|-------------|---|-------|---|
| none, ↑, ↓, ←, →, ↖, ↗, ↙, ↘ (9 states) | × | `SEL` `STA` `B` `A` | 36 combinations |
| — | | ↑ ↓ ← → taps on their own | 4 more (8 with diagonals) |

Up + Down and Left + Right are not valid D-pad states, so they never appear.
Two-button chords are two presses, and each plays its own combination's sound.

**How a press picks its sound**

1. If a chart note of that button (or that D-pad tap) is inside the
   judgment window, the press plays **that note's sound** and is judged as a
   hit. A note written with exactly that combination comes first, then the
   earliest note of that button (each lane is judged on its own).
2. Otherwise it plays the sound **currently assigned to that combination** in
   the keysound table. If that combination's sound doesn't fit the music at that
   moment, the player hears it, so a wrong key combination sounds off the way it
   should.
3. A combination with nothing assigned plays the default off sound for
   buttons (a noise "clunk", the same in every song), and nothing for D-pad
   presses.

**Combination presses also press the D-pad.** Pressing Left+B plays the B
combination's sound and is also a Left press: if a song gives Left taps their
own sound, every Left+B press plays it too. Keep D-pad sounds silent (the
default) unless that is what you want.

**Several directions in one frame:** if a chart has a tap for exactly those
directions together (a diagonal tap), the press hits it; otherwise each
direction counts as its own press (e.g. a Left long note starting together
with an Up tap).

**At song start** every combination starts with the sound of its first note
(as in beatmania), so even a press before the first note fits the song.

**How the table changes during the song**

- **Automatic:** after each note, that combination's entry becomes the sound
  of its next note in the chart (the beatmania approach). The Python tool works
  this out when it compiles the song.
- **Explicit:** the score can set an entry at any beat, for example to make
  `←+B` a wave-channel stab for the chorus.

Score sketch:

```python
song.chart.note("B", beat=0, sound=lead("E5"))
song.chart.note("LEFT+B", beat=14, sound=wave("E6"))             # Left held + B
song.chart.note("UP", beat=20, sound=noise("crash"))           # D-pad tap with its own sound
song.keysounds.at(beat=32).set("DOWN+A", lead("A3"))           # pin a sound for free presses
```

**On the GB:** the table is 44 entries of 1 byte each in WRAM (a sound ID, an
index into the song's sound table), updated as notes pass and by events in the
chart. A player sound can use any of the four channels. It has priority over the
background music on its channel for its length, the same way games play sound
effects over music.

## Sound and judgment

- **Missed note:** its sound is not played, leaving a gap in the music.
- **Combo:** Great and Good continue it; Bad and Miss break it. A completed
  long note adds 1. The combo counter is hidden until the first hit.
- **Wrong press:** plays the sound assigned to that key combination (see
  above), which usually sounds off.
- Judgment windows are whole frames, because input is read once per frame
  (~16.7 ms): Great ±2, Good ±5, Bad ±8.
- Real hardware, emulators and screens all add different amounts of latency, so
  the options have an audio/visual offset (up to ±20 frames), with a
  calibration test to find it.

## Song start and end

- **2 seconds of silence before the music.** The notes start scrolling in
  from the top right away, but the music and the first note only reach the
  judgment line after 2 s, so the player has time to see what's coming. The
  mascot already bounces in time, and the beat lines count in. Bars have a
  solid line, beats a dotted one, in the song's own meters (5/4, 3/2, 7/8,
  changes in the middle of the song).
- **2 seconds after the last note** before the results screen, so the song
  doesn't stop abruptly.
- The song-select preview skips the silence and starts the music at once.
  It plays the song as a perfect player would hear it: the music plus every
  note's own sound at its time (and the chart's auto notes).

## Difficulties

- A song has up to three charts, **EASY**, **NORMAL** and **HARD**, over
  the same music. Not every song has all three; a song can have just one.
  Each chart has a level, 1 (easiest) to 10.
- The player chooses one difficulty for the whole song select (it is kept
  in the save). Every song plays its chart for it; a song without that chart
  plays the closest one it has, **easier first** (HARD → NORMAL → EASY).
- **Select** on the song select picks the highlighted song's next chart
  (EASY → NORMAL → HARD → EASY, skipping the ones it doesn't have); with one
  chart it does nothing.
- Under the logo, tabs show the highlighted song's charts: the one it plays
  in its color (EASY green, NORMAL gold, HARD pink), its other charts dim.
  Each song's entry shows the level of the chart it plays, with a star in
  that chart's color.
- Each chart has its own best result; the results screen shows the chart
  and its level under the title.
- Songs can belong to an **album** (one per song). When any song has one,
  the separator under the tabs shows the album listed, `< ALL SONGS >`
  first, and **Left/Right** page through ALL SONGS → album 1 → album 2 → …
  → ALL SONGS (both ways, wrapping). Songs are sorted by title and albums by
  name, in character order. The highlighted song stays highlighted when the
  new album has it (its preview plays on), else the album's first song is.
  The album is kept while the game runs (not in the save).
- Player parts are not in the background music. A chart may leave some of
  their notes out (an EASY chart with fewer notes): those become **auto
  notes** (below), so the melody has no holes. Easier charts can also keep
  the melody on simpler keys (fewer D-pad combinations, chords and long
  notes): every note carries its own sound, so it sounds the same.

## Auto notes

- Every note of a player part that a chart doesn't give the player is
  played by the game itself, at its time, with the sound it would have had.
  A note the chart's lane map drops keeps the voice and octave of the
  passage it was dropped from (e.g. NORMAL's octave-up bar, played on
  plain buttons in EASY, keeps its dropped 8ths an octave up too); a note
  the chart never reaches is the part's own instrument and pitch. So EASY
  can drop half the melody and the song still sounds whole.
- Auto notes are not drawn and not judged: they give no score or combo,
  can't be missed and don't count for the auto-pause. They play on the music's
  clock, so the timing offset setting doesn't move them, and they wait while
  the game is paused.
- They are player sounds: an auto note takes its channel like a hit's sound.
  Where a chart note starts at the same time with a sound on the same
  channel, the chart note is the one heard (the auto note is left out).
- The song-select preview plays them too, with the chart's note sounds.
- In the score: a chart note made from a part's note by `from_track` plays
  that note; every other note of the part is an auto note of that chart
  (`song.part(..., auto=False)` turns them off for a part charted by hand).

## Pause

`START` is a note button, so there is no pause button.

- **Auto-pause:** if notes keep going by with **no button pressed for 1
  second** after a missed note, the game pauses and shows a menu:
  **Continue, Retry, Quit**.
- The timer only starts at a missed note, and the game pauses only once at
  least **two** notes have been missed since the last press. So long rests in
  a song never trigger it, and neither does missing the last note before a
  rest. If the notes are more than 1 second apart, the menu opens at the
  second missed note.
- **Continue** goes on after a count-in of 40 frames (about 2/3 s).

## Animation and song scenes

- Every song gets the **shared default scene**: a mascot that bounces on the
  beat in front of a night skyline, plus an equalizer that reacts to hits.
- A song can add its **own scene script**: commands timed to the music, with
  an escape into raw assembly.
- A song can go further with a **custom scene**: its own art, palettes and
  animation code, keeping or dropping each part of the default scene. See
  [custom-scenes.md](custom-scenes.md).

From [`songs/scenes/first_steps.asm`](../songs/scenes/first_steps.asm), which
songc includes in the song:

```asm
FirstSteps_Scene:
    scene_default                       ; the shared mascot and skyline
.phrase
    scene_rebase                        ; waits below count from this beat
    ; ...
    scene_wait_beat 8                   ; bar 3: the lead switches to the wave voice
    scene_emote EMOTE_EXCLAIM, 30       ; "!" over the mascot for one beat
    scene_asm                           ; raw assembly from here on
        ld a, MASCOT_GREEN
        ld [wSceneMascotPal], a
        scene_resume                    ; back to the script
    ; ...
    scene_wait_beat 16
    scene_jump .phrase
```

Scene commands are RGBDS macros that turn into bytes for a small interpreter.
`scene_asm` runs the bytes that follow it as code, and `scene_resume` hands
control back to the script. A scene draws in its box of the right panel; the
lanes and the rest of the screen belong to the playfield.

## How this fits the hardware

- **Notes are background tiles, not sprites.** The GB shows at most 10 sprites
  per scanline, and a chord across five 16-px lanes would already use all 10.
  With background tiles, one scroll register (`SCY`) moves every lane
  together. New note rows are written into the tile map just above the
  visible area.
- **The right panel is the window layer.** The window always covers a
  rectangle down to the bottom-right corner of the screen (`WX` = 88 + 7,
  `WY` = 0), so the panel stays still while the lanes scroll.
- **The bottom strip** has to stay still too. During the HBlank of scanline
  126 an LYC interrupt switches the background to the second tile map and
  sets a fixed scroll, so lines 127–143 (judgment line + icons) never move.
  Held icons are other tiles swapped into that map.
- **The judgment word** is halfway between the combo and the counters, which
  is half a tile off the window's grid. The same interrupt hides the window
  for 4 lines above the word and 4 below it: the window's line counter stops
  while it is hidden, so what follows moves down.
- **Key beams are sprites** (the playfield's 8 OAM slots: 2 per lane, so at
  most 4 lanes get a beam at once) with the "behind the background" flag:
  they only show over the lane background color, so notes stay on top.
- **Sprites are otherwise free** for the animation box, hit effects and
  judgment text.
