# Development

## Requirements

Developed and tested on Linux. macOS and WSL should work too but are untested;
Windows without WSL is not supported (the Makefile needs a Unix shell and `find`).

- [RGBDS](https://rgbds.gbdev.io/) **1.0+** (`rgbasm`, `rgblink`, `rgbfix` on `PATH`)
- GNU Make
- Python **3.12+**; the build uses only its standard library
- For the tests: a project venv with PyBoy, pytest, pytest-xdist and Pillow
  (run the second command again when `requirements-dev.txt` changes):
  ```sh
  python3 -m venv --without-pip .venv
  python3 -m pip --python .venv/bin/python install -r requirements-dev.txt
  ```
- For `make run` and `make smoke`: [SameBoy](https://sameboy.github.io/)
  (`sameboy` and `sameboy_tester` on `PATH`, or give their paths with
  `SAMEBOY=...` and `SAMEBOY_TEST=...`)

## Commands

```sh
make          # build/twinote_rhythm.gbc (+ .map and .sym)
make run      # open in SameBoy; the .sym file gives labels in its debugger
make smoke    # headless run in SameBoy's tester; writes build/twinote_rhythm.bmp
make test     # the ROM's tests: pytest + PyBoy, in parallel (TEST_JOBS=4: 4 at once, 0: one by one)
make web      # build/web: the web player; make run-web also serves it (see web-player.md)
make test-web # the web player's tests, in Node 20 or later
make clean

.venv/bin/python -m pytest tools/tests       # the tools' tests (songc, scenegfx, the song list)
.venv/bin/python tools/make_screenshots.py   # retake docs/screens, after make
```

The ROM is **CGB-only**, uses **MBC5** with battery-backed RAM, and is padded
with `$FF`. Expansions: [expansions.md](expansions.md).

## Directory layout

```
.
├── Makefile              build / run / test
├── src/
│   ├── core/             boot, interrupt vectors, frame order, song start
│   ├── audio/            sound driver
│   ├── play/             playfield: notes, input, judgment
│   ├── scene/            scenes: the default one and the custom scene API
│   ├── menu/             title, options, song select, results
│   ├── save/             battery save
│   └── include/          shared: hardware, conventions, song data format
├── songs/                one score per file (test_*: for the tests)
│   └── scenes/           their scenes and art
├── gfx/                  scripts that draw the engine's graphics
├── tools/
│   ├── songc/            the song compiler (the score DSL)
│   ├── scenegfx.py       scene art: PNG to GB tiles
│   ├── gen_song_list.py  the song table
│   ├── build_web.py      the web player's page
│   ├── make_screenshots.py
│   └── tests/            the tools' tests
├── tests/                the ROM's tests (pytest + PyBoy)
├── web/                  the web player (web-player.md); vendor/: the emulator it runs
├── docs/                 documentation
└── build/                generated: ROM, .map, .sym, objects (git-ignored)
```
