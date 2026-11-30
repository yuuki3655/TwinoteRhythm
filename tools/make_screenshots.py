#!/usr/bin/env python3
"""Take the README screenshots from the real ROM (PyBoy, headless).

Usage (after `make`, with the project venv):
    .venv/bin/python tools/make_screenshots.py [OUT_DIR]   (default: docs/screens)

Writes title.png, select.png, play.png, play-holds.png, scene-custom.png,
scene.png, pause.png and results.png at 3x. The play shots come from a perfect
autoplay of a song (the same one the tests use), taken at fixed song frames, so
the pictures are the same every run. README.md and docs/game-design.md show
them.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from PIL import Image  # noqa: E402

from conftest import BOOT_FRAMES, STATE_MENU, STATE_RESULTS, Emu  # noqa: E402
import test_songs  # noqa: E402

SCALE = 3
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screens"

# (file, song (songs/*.py stem), song frame to take it at)
PLAY_SHOTS = [
    ("play.png", "neon_drive", 1130),
    ("play-holds.png", "lamplight_rain", 1594),   # B and START long notes
    ("scene-custom.png", "sakura_ranbu", 2654),  # its custom scene, and a long note
    ("scene.png", "starlit_lullaby", 990),     # the mascot's heart emote
]
RESULTS_SONG = "neon_drive"
PAUSE_SHOT = ("pause.png", "first_steps", 700)  # opened through the test hook


def save(emu, name):
    img = emu.pb.screen.image.convert("RGB")
    img.resize((img.width * SCALE, img.height * SCALE), Image.NEAREST).save(OUT / name)
    print("wrote", OUT / name)


def booted():
    emu = Emu()
    emu.run(BOOT_FRAMES + 80)          # the title screen has faded in
    return emu


class Done(Exception):
    pass


def autoplay(song, shots, results=None, pause=None):
    """Autoplay `song`, saving a screenshot at each (song frame, file). With
    `pause` = (song frame, file), open the pause menu there, save it and stop."""
    emu = booted()
    if emu.read("hGameState") != STATE_MENU:
        emu.go_to(STATE_MENU)
    chart = test_songs.Chart(song)
    emu.start_song(chart.name, settle=0)
    todo = sorted(shots)
    run = emu.run

    def run_and_shoot(n=1):
        for _ in range(n):
            run(1)
            if todo and emu.read16("wSongFrame") >= todo[0][0]:
                save(emu, todo.pop(0)[1])
            if pause and emu.read16("wSongFrame") >= pause[0]:
                emu.pb.memory[emu.addr("wPlayDebugPause")] = 1
                run(30)                 # menu drawn, lanes dimmed
                save(emu, pause[1])
                raise Done
    emu.run = run_and_shoot
    try:
        test_songs.autoplay(emu, chart)
    except Done:
        pass
    emu.run = run
    if results:
        assert emu.read("hGameState") == STATE_RESULTS
        run(90)                         # results count-up and NEW RECORD
        save(emu, results)
    emu.stop()


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    emu = booted()
    save(emu, "title.png")
    emu.go_to(STATE_MENU)
    emu.run(30)
    save(emu, "select.png")
    emu.stop()

    by_song = {}
    for name, song, frame in PLAY_SHOTS:
        by_song.setdefault(song, []).append((frame, name))
    for song, shots in by_song.items():
        autoplay(song, shots, "results.png" if song == RESULTS_SONG else None)
    name, song, frame = PAUSE_SHOT
    autoplay(song, [], pause=(frame, name))


if __name__ == "__main__":
    main()
