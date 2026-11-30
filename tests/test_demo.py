"""The TestDemo song (songs/test_demo.asm) has every kind of note, and it can
be played perfectly through the joypad.

Its chart is hand-written, so it is read back from the ROM (TestDemo_Chart) and
played with test_songs.autoplay, like the songc songs.
"""
from conftest import ROM, STATE_RESULTS, load_symbols
from test_songs import autoplay

PAD_NAMES = ["A", "B", "SELECT", "START", "RIGHT", "LEFT", "UP", "DOWN"]   # bit order
DPAD = {"UP", "DOWN", "LEFT", "RIGHT"}
CHART_NOTE, CHART_HOLD, CHART_KEYSOUND, CHART_END = 1, 2, 3, 0xFF


def keys(combo):
    return frozenset(n for i, n in enumerate(PAD_NAMES) if combo >> i & 1)


class DemoChart:
    """The parts of test_songs.Chart that autoplay uses."""
    name = "TestDemo"

    def __init__(self):
        rom = ROM.read_bytes()
        bank, addr = load_symbols()["TestDemo_Chart"]
        pc = bank * 0x4000 + addr - 0x4000
        self.notes, self.holds, self.btn_holds = [], [], []
        while True:
            frame, kind = rom[pc] | rom[pc + 1] << 8, rom[pc + 2]
            if kind == CHART_END:
                self.length = frame             # (the demo ends its chart at its length)
                break
            k = keys(rom[pc + 3])
            if kind == CHART_NOTE:
                self.notes.append((frame, k))
            elif kind == CHART_HOLD:
                end = rom[pc + 4] | rom[pc + 5] << 8
                if k <= DPAD:
                    self.holds.append((frame, end, next(iter(k))))
                else:
                    self.btn_holds.append((frame, end, next(iter(k - DPAD))))
            pc += 7 if kind == CHART_HOLD else 5


def test_demo_has_every_kind_of_note():
    c = DemoChart()
    taps = {k for _, k in c.notes if k <= DPAD}
    assert {frozenset([d]) for d in DPAD} <= taps, "a tap in every direction"
    assert sum(len(k) == 2 for k in taps) == 4, "the four diagonals"
    assert {next(iter(k - DPAD)) for _, k in c.notes if k - DPAD} == {"SELECT", "START", "B", "A"}
    assert any(k & DPAD and k - DPAD for _, k in c.notes), "combination notes"
    assert {d for _, _, d in c.holds} == DPAD, "a long note in every direction"
    assert {b for _, _, b in c.btn_holds} == {"SELECT", "START", "B", "A"}, "a long note on every button"
    overlap = [(a, b) for a in c.holds for b in c.holds
               if a is not b and a[0] < b[0] < a[1]]
    assert overlap, "two D-pad long notes at once"


def test_demo_perfect_play(emu):
    chart = DemoChart()
    emu.start_song("TestDemo", settle=0)
    autoplay(emu, chart)
    assert emu.read("hGameState") == STATE_RESULTS
    great, good, bad, miss = (emu.read16("wJudgeCounts", 2 * i) for i in range(4))
    holds = len(chart.holds) + len(chart.btn_holds)
    assert (bad, miss) == (0, 0)
    assert great + good == len(chart.notes) + holds
    assert emu.read16("wHoldsCompleted") == holds
    assert emu.read16("wMaxCombo") == len(chart.notes) + 2 * holds
