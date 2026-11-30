# Twinote Rhythm (ツイノートリズム)

**A rhythm game for the Game Boy Color where you play the melody yourself.**
Your left thumb shapes the sound on the D-pad, your right thumb plays it on
Select, Start, B and A. The Game Boy plays the bass and the drums; the tune is
yours. Every note you hit plays its sound, and every note you miss leaves a
hole in the melody.

**[Play it in your browser](https://yuuki3655.github.io/TwinoteRhythm/)**

| Title | Play | A song's own scene |
|-------|------|------------|
| ![Title screen](docs/screens/title.png) | ![Play screen (Neon Drive)](docs/screens/play.png) | ![Custom scene (Sakura Ranbu)](docs/screens/scene-custom.png) |
| **Long notes** | **Song select** | **Results** |
| ![Long notes on B and Start (Lamplight Rain)](docs/screens/play-holds.png) | ![Song select](docs/screens/select.png) | ![Results](docs/screens/results.png) |

The name is *twi* (twin, and 対, "a pair") + *note*: two thumbs, one melody.

## Features

- **Nine songs in three albums**, from a slow ballad to a 196 BPM
  rock song: *Warm Up*, *City Lights* and *Wa no Oto* (Japanese-style rock and a
  ballad).
- **EASY, NORMAL and HARD charts**, levels 1 to 10 (not every song has all
  three).
- **Keysounds**: each note, and each D-pad and button combination, can have its
  own sound. A wrong combination sounds wrong.
- **Animated scenes** that follow the music, and songs with their own art.
- Saved best results, adjustable scroll speed, and a timing calibration for
  your screen and emulator.
- **Songs are Python scripts.** You can add one
  [without touching the engine](#write-your-own-songs).

## How to play

Notes scroll down to the line at the bottom. Press the key when a note reaches
it, and hold it for a long note.

| Keys | Lane |
|------|------|
| D-pad | the left lane: arrows for all four directions |
| Select, Start, B, A | the four button lanes, left to right |

A note that needs the D-pad and a button together is two notes side by side.
There is no pause button, because Start is a note: stop playing for a moment
and the game pauses by itself.

On the song select, Select changes the difficulty and Left / Right change the
album.

## Build and run

You need [RGBDS](https://rgbds.gbdev.io/) 1.0 or later, GNU Make and Python
3.12 or later.

```sh
git clone https://github.com/yuuki3655/TwinoteRhythm.git
cd TwinoteRhythm
make                        # build/twinote_rhythm.gbc
make run                    # play it in SameBoy, if it is on your PATH
```

Or open `build/twinote_rhythm.gbc` in another Game Boy Color emulator. The ROM
is for the Game Boy Color only (MBC5, with battery save).

`make run-web` builds the [web player](docs/web-player.md) and serves it at
<http://127.0.0.1:8000>, to play in a browser.

See [Development](docs/development.md) for the tests and the code's layout.

## Write your own songs

A song is one Python script. It writes the music and the notes to play, and
the compiler turns both into Game Boy data, so they always match. A short
taste:

```python
from songc import Noise, Pulse, Song

song = Song(name="MySong", title="MY SONG", bpm=120, level=3)

lead = Pulse(duty=2, env=0xF3)
bass = Pulse(duty=1, env=0xA2)

song.track("pulse2", bass).notes("C3/8 C4 C3 C4 | A2 A3 A2 A3")     # the GB plays this
melody = song.part(lead)                                            # you play this
melody.notes("C5/4 E5 G5 E5")
song.chart.from_track(melody, {"C": "SELECT", "E": "START", "G": "B"})
song.chart.hold("UP", beat=4, beats=4, sound=Noise()("open", beats=1))
```

Save it as `songs/my_song.py` and run `make`, or keep your songs in a folder of
their own and build them as an [expansion](docs/expansions.md).

## Documentation

| Read this | For |
|-----------|-----|
| [Game design](docs/game-design.md) | the rules: notes, judgment, difficulties, scenes |
| [songc](tools/songc/README.md) | writing songs: the full reference |
| [Custom scenes](docs/custom-scenes.md) | giving a song its own art and animation |
| [Expansions](docs/expansions.md) | building a folder of your own songs |
| [How it works](docs/how-it-works.md) | the engine in short: pipeline, timing, song format |
| [Engine contract](docs/engine-contract.md) | the engine in detail: module APIs and data formats |
| [Web player](docs/web-player.md) | playing it in a browser: building and how it works |
| [Development](docs/development.md) | tools, commands, tests, directory layout |

## License

Copyright 2026 Yuki Hamada

Everything in this repository (the engine, the tools, the tests, the docs, and
the songs and art) is licensed under the [Apache License, Version 2.0](LICENSE),
except the emulator in [web/vendor/binjgb](web/vendor/binjgb), by Ben Smith,
which is under the [MIT license](web/vendor/binjgb/LICENSE).
[Expansions](docs/expansions.md) are separate works with their own terms.
