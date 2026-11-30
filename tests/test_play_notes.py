"""D-pad note shapes (songs/test_play_notes.asm): sharp triangle arrows (Left
/ Right against their side's edge), an arrow with a shaft for a diagonal
(a diagonal tap, or a long note starting while a perpendicular one is held:
in the Up / Down color, against its Left / Right side's edge), "chevron
rail" hold bodies 8 px wide (Left / Right: a narrow rail against their
side's edge), the 1-px gap around a note drawn on a body, the body's held /
dimmed looks, and two overlapping long notes as two rails, each in its own
color.

Rows on a beat line are skipped where that matters: the beat line crosses
every lane, and the test chart has no SELECT notes, so it is found in the
SELECT lane.
"""
from collections import Counter

import pytest

from test_play import JUDGE_LINE, P, hold_at, run_to, start

BODY = range(10, 18)        # hold body: lane x 4-11 (the lane starts at x 6)
LEFT_RAIL = range(6, 12)    # lane x 0-5 (D-pad tiles 0-1)
RIGHT_RAIL = range(16, 22)  # lane x 10-15 (D-pad tile 2)
# The D-pad lane's background (#0e2a3c): PyBoy shows a 5-bit channel c as c << 3.
LANE_BG = (8, 40, 56)
SELECT_X = 30               # in the SELECT lane, on a dot of the beat lines


def lane_marks(screen, y):
    """x in the D-pad lane (6-21) whose color differs from the background."""
    return [x for x in range(6, 22) if tuple(screen[y, x, :3]) != LANE_BG]


def beat_row(screen, y):
    bg = Counter(tuple(screen[r, SELECT_X, :3]) for r in range(JUDGE_LINE)).most_common(1)[0][0]
    return tuple(screen[y, SELECT_X, :3]) != bg


def brightness(px):
    return int(px[0]) + int(px[1]) + int(px[2])


def test_hold_body_is_8_px_with_chevrons_every_8_rows(emu):
    start(emu, "TestPlayNotes")
    run_to(emu, 400)                        # Up hold 420-560, not hit yet
    s = emu.screen()
    head = JUDGE_LINE - (P(420) - P(399))   # head's bottom row
    rows = range(head - 70, head - 10)      # body only (the Right tap is above)
    for y in rows:
        if beat_row(s, y):
            continue
        assert lane_marks(s, y) == list(BODY), f"row {y}"
        assert brightness(s[y, 10]) < 100 and brightness(s[y, 17]) < 100, "outline"
    # a chevron every 8 rows: the pattern repeats, and isn't a plain bar
    for y in rows[:-8]:
        assert (s[y, 10:18] == s[y + 8, 10:18]).all()
    assert len({bytes(s[y, 10:18, :3].tobytes()) for y in rows[:8]}) > 2


@pytest.mark.parametrize("f", [400, 1000, 1650, 1900])
def test_a_very_long_hold_is_drawn_all_the_way(emu, f):
    """songs/test_play_longhold.asm: a held Up hold over 2,500 px (312
    bands): every band up the lane is drawn with the hold's body, from early
    in the hold to near its end, also the band 255 bands above its head's
    (on screen around frame 1650), where the slot's 8-bit band range
    (wSlotBands) wraps."""
    start(emu, "TestPlayLongHold")
    hold_at(emu, 60, "UP")
    run_to(emu, f)
    s = emu.screen()
    for y in range(JUDGE_LINE - 8):         # (above the held lane's key beam)
        if beat_row(s, y):
            continue
        assert lane_marks(s, y) == list(BODY), f"row {y}"
    emu.release("UP")


def test_note_on_a_hold_body_keeps_a_1_px_gap(emu):
    start(emu, "TestPlayNotes")
    hold_at(emu, 420, "UP")
    run_to(emu, 450)                        # Right tap at 500 on the held body
    s = emu.screen()
    bottom = JUDGE_LINE - (P(500) - P(449))
    top = bottom - 7
    assert all(lane_marks(s, y) for y in range(top, bottom + 1)), "the tap"
    for y in (top - 1, bottom + 1):         # gap rows: body cleared
        assert beat_row(s, y) or not lane_marks(s, y), f"gap row {y}"
    for y in (top - 2, bottom + 2):         # body right next to the gap
        assert beat_row(s, y) or lane_marks(s, y) == list(BODY), f"body row {y}"
    emu.release("UP")


def tap_rows(emu, f):
    """The lane marks of each row of the tap at frame f, top row first."""
    run_to(emu, f - 25)
    s = emu.screen()
    bottom = JUDGE_LINE - (P(f) - P(f - 26))
    return [lane_marks(s, y) for y in range(bottom - 7, bottom + 1)]


def spans(rows):
    """(first x, width) of each row; every row is one solid run."""
    for xs in rows:
        assert xs and xs == list(range(xs[0], xs[0] + len(xs))), xs
    return [(xs[0], len(xs)) for xs in rows]


def test_taps_are_sharp_triangles(emu):
    start(emu, "TestPlayNotes")
    up = spans(tap_rows(emu, 100))          # lane x 3-12, centered
    assert [w for _, w in up] == [2, 4, 4, 6, 6, 8, 8, 10]
    assert all(x + w // 2 == 14 for x, w in up)
    down = spans(tap_rows(emu, 130))
    assert down == up[::-1]
    side = (2, 4, 5, 6, 6, 5, 4, 2)         # Left / Right: against their side's edge
    assert spans(tap_rows(emu, 160)) == [(12 - w, w) for w in side]     # lane x 0-5
    assert spans(tap_rows(emu, 190)) == [(16, w) for w in side]         # lane x 10-15


# The up-right arrow (lane x 8-15, x 14-21 on screen), top row first
ARROW_UPRIGHT = [
    "...........####.",
    "..........#++++#",
    "...........#+oo#",
    "..........#+ooo#",
    ".........#+oo#+#",
    "........#+oo#.#.",
    "........#+o#....",
    ".........##.....",
]


def arrow_marks(up, left):
    """lane_marks of each row of a diagonal arrow (up-left / down-left:
    mirrored, lane x 0-7)."""
    rows = ARROW_UPRIGHT if up else ARROW_UPRIGHT[::-1]
    if left:        # (the highlight is on the top / left edges: compare marks only)
        rows = [r[::-1] for r in rows]
    return [[6 + i for i, c in enumerate(r) if c != "."] for r in rows]


def note_hues(emu, f):
    """Hues of the note at frame f."""
    s = emu.screen()
    bottom = JUDGE_LINE - (P(f) - P(frame_now(emu)))
    return {hue(s[y, x]) for y in range(bottom - 7, bottom + 1) for x in range(6, 22)} - {None}


def frame_now(emu):
    return emu.read16("wSongFrame") - 1


@pytest.mark.parametrize("f, up, left, color", [
    (230, True, True, "amber"), (260, True, False, "amber"),
    (290, False, True, "cyan"), (320, False, False, "cyan")],
    ids=["up-left", "up-right", "down-left", "down-right"])
def test_diagonal_tap_is_an_arrow_in_the_up_down_color(emu, f, up, left, color):
    """A diagonal: an arrow with a shaft pointing to the corner, against its
    Left / Right side's edge (lane x 0 or 15), in the Up / Down color."""
    start(emu, "TestPlayNotes")
    rows = tap_rows(emu, f)
    assert rows == arrow_marks(up, left)
    assert min(min(r) for r in rows) == 6 if left else max(max(r) for r in rows) == 21
    assert note_hues(emu, f) == {color}


def pale_pixels(s, y0, y1):
    """Body pixels in the highlight color (brightest)."""
    return sum(brightness(s[y, x]) > 500 for y in range(y0, y1) for x in BODY)


def test_held_hold_is_brighter_and_missed_hold_is_dimmed(emu):
    start(emu, "TestPlayNotes")
    run_to(emu, 415)
    normal = pale_pixels(emu.screen(), 40, 90)
    hold_at(emu, 420, "UP")
    run_to(emu, 440)                        # the whole body redrawn by now
    s = emu.screen()
    assert pale_pixels(s, 65, 115) > normal * 2, "held: brighter"
    emu.release("UP")

    start(emu, "TestPlayNotes")             # again, without playing the hold
    run_to(emu, 445)                        # head missed at 429
    s = emu.screen()
    tap_top = JUDGE_LINE - (P(500) - P(444)) - 7
    for y in range(tap_top + 10, JUDGE_LINE - 8):
        if beat_row(s, y):
            continue
        marks = lane_marks(s, y)                # (chevrons are cut out)
        assert marks[0] == 10 and marks[-1] == 17, f"dimmed body row {y}"
        assert all(brightness(s[y, x]) < 300 for x in BODY), f"row {y} not dimmed"


def hue(px):
    """'amber' (Up), 'cyan' (Down) or 'green' (Left / Right) for a bright
    pixel, else None."""
    r, g, b = (int(c) for c in px[:3])
    if r + g + b < 300:
        return None
    return "amber" if r > g else "cyan" if b >= g else "green"


@pytest.mark.parametrize("head, rail, tap", [(820, LEFT_RAIL, 890), (1020, RIGHT_RAIL, 1090)],
                         ids=["left", "right"])
def test_left_and_right_holds_are_rails_on_their_side(emu, head, rail, tap):
    start(emu, "TestPlayNotes")
    run_to(emu, head - 25)
    s = emu.screen()
    bottom = JUDGE_LINE - (P(head) - P(head - 26))
    top = JUDGE_LINE - (P(tap) - P(head - 26)) + 3     # below the tap
    for y in range(top, bottom - 10):
        if beat_row(s, y):
            continue
        assert lane_marks(s, y) == list(rail), f"row {y}"
        assert {hue(s[y, x]) for x in rail} - {None} == {"green"}, f"row {y}"


def test_up_tap_on_the_left_rail_keeps_a_1_px_gap(emu):
    """The left rail reaches the lane's edge (lane x 0-1 is in D-pad tile 0):
    a note on it clears the rail there too."""
    start(emu, "TestPlayNotes")
    hold_at(emu, 820, "LEFT")               # (held: no chevrons cut out)
    run_to(emu, 865)                        # Up tap at 890 on the Left hold
    s = emu.screen()
    bottom = JUDGE_LINE - (P(890) - P(864))
    top = bottom - 7
    for y in (top - 1, bottom + 1):         # gap rows: rail cleared
        assert beat_row(s, y) or not lane_marks(s, y), f"gap row {y}"
    for y in (top - 2, bottom + 2):         # the rail right next to the gap
        assert beat_row(s, y) or lane_marks(s, y) == list(LEFT_RAIL), f"rail row {y}"
    emu.release("LEFT")


def test_overlapping_holds_are_two_rails_in_their_own_colors(emu):
    """A Right hold starting during an Up hold: on the lines they share, the
    Up hold is a narrow amber rail on the left (lane x 0-5), next to the
    Right hold's green rail on the right (lane x 10-15), each in its own
    D-pad tile. Below the Right head, the Up body is full width again."""
    start(emu, "TestPlayNotes")
    run_to(emu, 1175)
    s = emu.screen()
    up_head = JUDGE_LINE - (P(1200) - P(1174))
    right_head = JUDGE_LINE - (P(1240) - P(1174))
    assert right_head - 8 > 20, "the shared part is on screen"
    for y in range(4, right_head - 16):     # (not in a map row with the head)
        if beat_row(s, y):
            continue
        marks = lane_marks(s, y)
        assert marks == list(LEFT_RAIL) + list(RIGHT_RAIL), f"row {y}"
        assert {hue(s[y, x]) for x in LEFT_RAIL} - {None} == {"amber"}, f"row {y}"
        assert {hue(s[y, x]) for x in range(17, 21)} - {None} == {"green"}, f"row {y}"
    for y in range(right_head + 10, up_head - 10):
        if beat_row(s, y):
            continue
        assert lane_marks(s, y) == list(BODY), f"row {y}: one full-width body"
        assert {hue(s[y, x]) for x in BODY} - {None} == {"amber"}, f"row {y}"


def test_long_note_starting_during_another_has_a_diagonal_head(emu):
    """The Right hold starts while the Up hold is held: from there both are
    held, so its head is the up-right arrow (amber, against the right edge)."""
    start(emu, "TestPlayNotes")
    run_to(emu, 1175)
    s = emu.screen()
    bottom = JUDGE_LINE - (P(1240) - P(1174))
    assert [lane_marks(s, y) for y in range(bottom - 7, bottom + 1)] == arrow_marks(True, False)
    assert note_hues(emu, 1240) == {"amber"}


def test_long_notes_starting_together_have_one_diagonal(emu):
    """Down + Left holds starting on the same frame: one down-left arrow
    (cyan, against the left edge), then the Left rail (green) on the left and
    the Down rail (cyan) on the right."""
    start(emu, "TestPlayNotes")
    run_to(emu, 1455)
    s = emu.screen()
    bottom = JUDGE_LINE - (P(1480) - P(1454))
    assert [lane_marks(s, y) for y in range(bottom - 7, bottom + 1)] == arrow_marks(False, True)
    assert note_hues(emu, 1480) == {"cyan"}
    for y in range(4, bottom - 16):         # (not in a map row with the head)
        if beat_row(s, y):
            continue
        assert lane_marks(s, y) == list(LEFT_RAIL) + list(RIGHT_RAIL), f"row {y}"
        assert {hue(s[y, x]) for x in LEFT_RAIL} - {None} == {"green"}, f"row {y}"
        assert {hue(s[y, x]) for x in RIGHT_RAIL} - {None} == {"cyan"}, f"row {y}"
