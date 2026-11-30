"""Shared test harness: builds the ROM and runs it headless in PyBoy.

Usage in a test:
    def test_something(emu):
        emu.run(120)                      # frames
        assert emu.read16("wSongFrame") > 0
        emu.press("A", frames=2)          # hold A for 2 frames, then release
"""
import os
import pathlib
import subprocess

import pytest
from pyboy import PyBoy

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROM = ROOT / "build" / "twinote_rhythm.gbc"
SYM = ROOT / "build" / "twinote_rhythm.sym"
BUILT = "TWINOTE_TEST_ROM_BUILT"      # environment variable: see pytest_configure


def expansion_rom(name: str) -> pathlib.Path:
    """The ROM of the expansion <name> (Makefile EXPANSIONS): core songs plus
    its own, built only when its folder has songs."""
    return ROOT / "build" / f"twinote_rhythm_{name}.gbc"

# PyBoy button names for our PAD_* bits.
BUTTONS = {"A": "a", "B": "b", "SELECT": "select", "START": "start",
           "RIGHT": "right", "LEFT": "left", "UP": "up", "DOWN": "down"}
BOOT_FRAMES = 120  # the CGB boot animation runs before our code
STATE_MENU, STATE_PLAY, STATE_RESULTS, STATE_TITLE, STATE_OPTIONS = range(5)


def load_symbols(path=SYM) -> dict[str, tuple[int, int]]:
    """name -> (bank, address) from an rgblink .sym file."""
    syms = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith(";"):
            continue
        loc, name = line.split()[:2]
        bank, addr = loc.split(":")
        syms[name] = (int(bank, 16), int(addr, 16))
    return syms


class Emu:
    def __init__(self, rom=ROM):
        rom = pathlib.Path(rom)
        self.pb = PyBoy(str(rom), window="null", cgb=True, sound_emulated=True)
        self.pb.set_emulation_speed(0)
        # the ROM's own symbols; patched copies of the ROM have none
        sym = rom.with_suffix(".sym")
        self.syms = load_symbols(sym if sym.exists() else SYM)

    def run(self, frames: int = 1):
        for _ in range(frames):
            self.pb.tick()

    def addr(self, name: str) -> int:
        return self.syms[name][1]

    def read(self, name: str, n: int = 1, offset: int = 0):
        a = self.addr(name) + offset
        if n == 1:
            return self.pb.memory[a]
        return [self.pb.memory[a + i] for i in range(n)]

    def read16(self, name: str, offset: int = 0) -> int:
        a = self.addr(name) + offset
        return self.pb.memory[a] | self.pb.memory[a + 1] << 8

    def io(self, address: int) -> int:
        return self.pb.memory[address]

    def hold(self, *names: str):
        for n in names:
            self.pb.button_press(BUTTONS[n])

    def release(self, *names: str):
        for n in names:
            self.pb.button_release(BUTTONS[n])

    def press(self, *names: str, frames: int = 2):
        self.hold(*names)
        self.run(frames)
        self.release(*names)

    def screen(self):
        """160x144 RGBA numpy array of the current frame."""
        return self.pb.screen.ndarray.copy()

    def screenshot(self, path):
        self.pb.screen.image.save(path)

    def sound(self):
        """Stereo samples produced during the last frame (numpy int8 array)."""
        return self.pb.sound.ndarray.copy()

    def song_index(self, name: str) -> int:
        """Index in SongList of the song defined by `song_begin <name>`."""
        base = self.addr("SongList")
        bank, addr = self.syms[f"Song_{name}"]
        for i in range(self.pb.memory[base]):
            e = base + 1 + 3 * i
            if self.pb.memory[e] == bank and (self.pb.memory[e + 1] | self.pb.memory[e + 2] << 8) == addr:
                return i
        raise KeyError(name)

    def start_song(self, name: str, settle: int = 2):
        """Start a song through the core's debug hook. Returns at the first
        frame boundary after the song has started (the playfield redraws with
        the LCD off, which takes a few frames), then runs `settle` frames."""
        starts = self.read("wSongStarts")
        self.pb.memory[self.addr("wDebugStartSong")] = self.song_index(name) + 1
        for _ in range(120):
            self.run(1)
            if self.read("wSongStarts") != starts:
                break
        else:
            raise AssertionError(f"song {name} did not start")
        self.run(settle)

    def go_to(self, state: int, max_frames: int = 120):
        """Switch screens through the core's debug hook and wait until done."""
        self.pb.memory[self.addr("wDebugGoTo")] = state + 1
        for _ in range(max_frames):
            self.run(1)
            if (self.read("hGameState") == state and self.read("wDebugGoTo") == 0
                    and self.io(0xFF40) & 0x80):
                self.run(4)   # the new screen's first Updates have run
                return
        raise AssertionError(f"did not reach state {state}")

    def stop(self):
        self.pb.stop(save=False)


def pytest_configure(config):
    """Build the ROM before the tests are collected: test_songs reads the
    compiled songs to know which charts there are. In parallel (pytest-xdist),
    the main process builds it, before it starts the workers."""
    if hasattr(config, "workerinput"):
        if BUILT not in os.environ:         # inherited from the main process
            raise pytest.UsageError("the ROM was not built: give pytest the path of tests/")
    elif not config.option.help:
        if subprocess.run(["make", "-s"], cwd=ROOT).returncode:
            raise pytest.UsageError("make failed: no ROM to test")
        os.environ[BUILT] = "1"


@pytest.fixture(scope="session")
def rom():
    """The ROM (built by pytest_configure)."""
    return ROM


@pytest.fixture
def emu(rom):
    """Booted and on the song select screen (skipping the title screen)."""
    e = Emu(rom)
    e.run(BOOT_FRAMES)
    if e.read("hGameState") != STATE_MENU:
        e.go_to(STATE_MENU)
    yield e
    e.stop()
