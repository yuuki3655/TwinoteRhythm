"""Bar lines (solid) and beat lines (dotted): songs/test_meter.asm has a
pickup and several meters; songs without a meter map are in 4/4."""
from itertools import chain, repeat

import pytest

from conftest import STATE_PLAY
from test_play import JUDGE_LINE, SEL, frame, press_at, run_to, start, state

BAR, BEAT = "bar", "beat"
FPS = 59.7275
SPEEDS = [0x00C0, 0x00E0, 0x0100, 0x0120, 0x0140, 0x0170, 0x01A0, 0x01D0, 0x0200]
TOLERANCE = 1       # px: rows are whole pixels, the lines' positions aren't


def seen(emu, lane=SEL):
    """{screen row: BAR or BEAT} of the lines in a lane without notes."""
    s = emu.screen()[:JUDGE_LINE - 8, lane.start + 1:lane.stop, :3]     # (+ 1: the separator)
    bg = s.reshape(-1, 3).min(axis=0)
    out = {}
    for y, row in enumerate(s):
        on = (row != bg).any(axis=1)
        if on.all():
            out[y] = BAR
        elif on.any():
            # the dots are every second pixel, starting at the separator
            assert list(on) == [x % 2 == 1 for x in range(len(on))], f"row {y}"
            out[y] = BEAT
    return out


def lines(pickup, meters, beats):
    """(beat, BAR or BEAT) from before beat 0 to `beats`. `meters`: (bars, spacings)."""
    first = meters[0][1]
    at = pickup - 20 * sum(first) / 2
    bars = chain(repeat(first, 20), *(repeat(m, n or 10 ** 6) for n, m in meters))
    out = []
    for m in bars:
        for i, n in enumerate(m):
            out.append((at, BEAT if i else BAR))
            at += n / 2
        if at > beats:
            return out


def expected(now, want, bpm, lead, speed=0x0140, offset=0):
    """{screen row (not rounded): style} while the picture of song frame `now` is up."""
    def P(f):
        return f * speed >> 8
    per_beat = 60 * FPS / bpm * speed / 256
    rows = {}
    for beat, style in want:
        y = JUDGE_LINE - (P(lead) + 4 + beat * per_beat - P(now - offset))
        rows[y] = style
    return rows


def check(emu, want, bpm, lead, speed=0x0140):
    now = frame(emu) - 1
    got = seen(emu)
    rows = expected(now, want, bpm, lead, speed)
    for y, style in got.items():
        assert any(abs(y - r) <= TOLERANCE and s == style for r, s in rows.items()), (now, y, style)
    inside = {r: s for r, s in rows.items() if 2 <= r <= JUDGE_LINE - 11}
    for r, style in inside.items():
        assert any(abs(y - r) <= TOLERANCE and s == style for y, s in got.items()), (now, r, style, got)
    return len(inside)


METERS = [(3, (2,) * 5), (2, (2, 2, 3)), (1, (2, 2)), (0, (4, 4, 4))]


def play(emu, song, want, bpm, lead, until, speed=0x0140):
    start(emu, song)
    count = 0
    for f in range(8, until, 12):
        run_to(emu, f)
        assert emu.read("hGameState") == STATE_PLAY
        count += check(emu, want, bpm, lead, speed)
    assert count > 50


@pytest.mark.parametrize("setting", [1, 5, 9])
def test_lines_follow_the_meters(emu, setting):
    """Pickup, 5/4, 7/8, 2/4 and 3/2, from the lead-in on, up to the next
    meters' bars: every line is in its place, and solid or dotted."""
    emu.pb.memory[emu.addr("wSettingSpeed")] = setting
    play(emu, "TestMeter", lines(1.5, METERS, 70), 120, 160, 1600, SPEEDS[setting - 1])


def test_the_bar_lines_of_4_4(emu):
    """No meter map: 4/4 from beat 0."""
    start(emu, "TestPlayEnd")
    want = lines(0, [(0, (2, 2, 2, 2))], 40)
    for f in range(8, 600, 12):
        run_to(emu, f)
        check(emu, want, 120, 0)


def test_the_lead_in_counts_back_in_the_first_meter(emu):
    start(emu, "TestMeter")
    run_to(emu, 30)
    check(emu, lines(1.5, METERS, 70), 120, 160)
    # on screen: the bar line of beat -3.5 (one 5/4 bar back from 1.5)
    assert sorted(seen(emu).values()).count(BAR) == 1


def test_a_line_survives_a_hit(emu):
    """The note on the second bar line disappears when hit (its band is drawn
    again); the bar line is still there, in every lane."""
    start(emu, "TestMeter")
    press_at(emu, 350, "A")
    run_to(emu, 351)
    assert state(emu)["counts"][0] + state(emu)["counts"][1] == 1
    run_to(emu, 353)
    s = emu.screen()
    y = JUDGE_LINE - 4 - (354 * 0x0140 // 256 - 352 * 0x0140 // 256)
    rows = [r for r in range(y - 2, y + 3)
            if (s[r, 25:40, :3] != s[r - 6, 25:40, :3]).any(axis=1).all()]
    assert rows, "no bar line in the SELECT lane"
    for x in (25, 41, 57, 73):                       # SELECT, START, B, A
        assert (s[rows[0], x:x + 14, :3] == s[rows[0], 25, :3]).all(), f"lane at {x}"


def test_restart_starts_the_meters_again(emu):
    """The meters are read again, also after another song."""
    want = lines(1.5, METERS, 70)
    start(emu, "TestMeter")
    run_to(emu, 900)
    start(emu, "TestPlayEnd")
    run_to(emu, 100)
    check(emu, lines(0, [(0, (2, 2, 2, 2))], 40), 120, 0)
    start(emu, "TestMeter")
    for f in (20, 160, 400, 700):
        run_to(emu, f)
        check(emu, want, 120, 160)


@pytest.mark.parametrize("setting", range(1, 10))
def test_a_fractional_bpm_does_not_drift(emu, setting):
    """The lines go by the exact tempo (meter_map), not the header's rounded
    BPM: after 5200 frames (186 beats) they are still in their place, at
    every speed."""
    emu.pb.memory[emu.addr("wSettingSpeed")] = setting
    start(emu, "TestTempo")
    want = lines(0, [(0, (2, 2, 2, 2))], 220)
    for f in (20, 300, 2000, 5200):
        run_to(emu, f)
        check(emu, want, 60 * FPS / 27.4, 100, SPEEDS[setting - 1])
