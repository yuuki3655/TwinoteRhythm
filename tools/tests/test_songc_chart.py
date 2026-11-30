"""Chart checker: every rule, held keys, ordering."""
import warnings

import pytest

from songc import SILENT, ChartError, ChartWarning, Pulse, Song, SongError
from songc.chart import PAD, check_chart, parse_combo

lead = Pulse()
S = lead("C5")


def new():
    return Song(name="T", title="T", bpm=120)


def check(song):
    return check_chart(song.chart, song.keysounds, song.clock)


def problems(song):
    with pytest.raises(ChartError) as e:
        check(song)
    return e.value.problems


def test_combo_names():
    assert parse_combo("LEFT+B") == PAD["LEFT"] | PAD["B"]
    assert parse_combo("sel") == parse_combo("SELECT") == 0x04
    assert parse_combo("Down + Sta") == 0x88
    with pytest.raises(ValueError, match="unknown key"):
        parse_combo("LEFT+X")
    with pytest.raises(SongError, match="beat 3"):
        new().chart.note("UPP", beat=3)


def test_up_and_down_together():
    s = new()
    s.chart.note("UP+DOWN+A", beat=2, sound=S)
    assert problems(s) == ["beat 2: note UP+DOWN+A: Up+Down together"]


def test_left_and_right_together():
    s = new()
    s.chart.tap("LEFT+RIGHT", beat=1.5)
    assert problems(s) == ["beat 1.5: tap LEFT+RIGHT: Left+Right together"]


def test_left_and_right_in_one_chord():
    s = new()
    s.chart.tap("LEFT", beat=3)
    s.chart.tap("RIGHT", beat=3)
    assert problems(s) == ["beat 3: chord LEFT+RIGHT: Left+Right together"]


def test_one_button_per_note():
    s = new()
    s.chart.note("B+A", beat=4, sound=S)
    [p] = problems(s)
    assert p.startswith("beat 4: note B+A has more than one button")


def test_hold_must_be_one_direction_or_one_button():
    s = new()
    s.chart.hold("UP+DOWN", beat=12, beats=2)
    s.chart.hold("UP+LEFT", beat=16, beats=2)
    s.chart.hold("B+A", beat=20, beats=2)
    s.chart.hold("LEFT+RIGHT+B", beat=24, beats=2)
    assert problems(s) == [
        f"beat {b}: hold {d}: a hold must be one direction (UP, DOWN, LEFT or RIGHT) or one button"
        for b, d in ((12, "UP+DOWN"), (16, "UP+LEFT"))] + [
        "beat 20: hold B+A has more than one button (write one hold per button)",
        "beat 24: hold LEFT+RIGHT+B: Left+Right together"]


# --- button holds -----------------------------------------------------------------

@pytest.mark.parametrize("b", ["SELECT", "START", "B", "A"])
def test_hold_on_every_button(b):
    s = new()
    s.chart.hold(b, beat=8, beats=2, sound=S)
    [e] = check(s)
    assert (e.kind, e.combo, e.frame, e.end_frame) == ("hold", PAD[b], s.frame(8), s.frame(10))


def test_button_hold_without_a_sound_plays_the_off_sound():
    s = new()
    assert s.chart.hold("A", beat=8, beats=2).sound is None
    assert s.chart.hold("UP", beat=8, beats=2).sound is SILENT


def test_combination_button_hold_gets_a_silent_tap():
    s = new()
    s.chart.hold("LEFT+B", beat=4, beats=2, sound=S)
    events = [(e.kind, e.combo, e.sound) for e in check(s)]
    assert events == [("hold", PAD["LEFT"] | PAD["B"], S), ("note", PAD["LEFT"], SILENT)]
    assert any("LEFT (D-pad part of LEFT+B)" in l for l in s.compile().splitlines())


def test_held_direction_is_added_to_a_button_hold():
    s = new()
    s.chart.hold("UP", beat=4, beats=8)
    s.chart.hold("A", beat=6, beats=2, sound=S)
    s.chart.note("B", beat=7, sound=S)           # during both: the A hold adds nothing
    events = [(e.kind, e.combo, e.written) for e in check(s)]
    assert events == [("hold", PAD["UP"], PAD["UP"]),
                      ("hold", PAD["UP"] | PAD["A"], PAD["A"]),
                      ("note", PAD["UP"] | PAD["B"], PAD["B"])]
    assert any("A (+UP) hold" in l for l in s.compile().splitlines())


def test_button_pressed_again_during_its_hold():
    s = new()
    s.chart.hold("B", beat=4, beats=4, sound=S)
    s.chart.note("B", beat=4, sound=S)           # with the head
    s.chart.note("LEFT+B", beat=6, sound=S)      # during it
    s.chart.note("B", beat=8, sound=S)           # end frame excluded: fine
    s.chart.note("A", beat=6, sound=S)           # another button: fine
    assert problems(s) == [
        "beat 4: note B while the B hold from beat 4 is held",
        "beat 6: note LEFT+B while the B hold from beat 4 is held"]


def test_overlapping_button_holds():
    s = new()
    s.chart.hold("A", beat=4, beats=4, sound=S)
    s.chart.hold("LEFT+A", beat=6, beats=4, sound=S)
    s.chart.hold("A", beat=10, beats=1, sound=S)     # touching is fine
    s.chart.hold("B", beat=4, beats=4, sound=S)      # another button: fine
    s.chart.hold("UP", beat=4, beats=4)              # a D-pad hold: fine
    assert problems(s) == [
        "beat 6: hold LEFT+A overlaps the A hold at beat 4 (ends at beat 8)"]


def test_all_four_buttons_with_held_ones():
    s = new()
    s.chart.hold("SELECT", beat=4, beats=4, sound=S)
    s.chart.hold("START", beat=4, beats=4, sound=S)
    s.chart.note("B", beat=6, sound=S)
    s.chart.note("A", beat=6, sound=S)
    assert problems(s) == ["beat 6: all four buttons at once (with SELECT+START held) "
                           "(A+B+SELECT+START is the soft-reset combo)"]


def test_held_button_far_from_the_pressed_one_warns():
    s = new()
    s.chart.hold("A", beat=4, beats=4, sound=S)
    s.chart.note("B", beat=5, sound=S)           # neighbours: fine
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check(s)
    s.chart.note("SELECT", beat=6, sound=S)
    with pytest.warns(ChartWarning, match=r"beat 6: chord SELECT\+A \(with A held\)"):
        check(s)


@pytest.mark.parametrize("d", ["UP", "DOWN", "LEFT", "RIGHT"])
def test_hold_in_every_direction(d):
    s = new()
    s.chart.hold(d, beat=8, beats=2)
    [e] = check(s)
    assert (e.kind, e.combo, e.frame, e.end_frame) == ("hold", PAD[d], s.frame(8), s.frame(10))


def test_overlapping_holds():
    s = new()
    s.chart.hold("UP", beat=4, beats=4)
    s.chart.hold("DOWN", beat=6, beats=4)
    s.chart.hold("UP", beat=10, beats=1)         # touching is fine
    assert problems(s) == ["beat 6: hold DOWN overlaps the UP hold at beat 4 (ends at beat 8): "
                           "Up+Down together"]


@pytest.mark.parametrize("a,b,why", [("LEFT", "RIGHT", ": Left+Right together"),
                                     ("RIGHT", "LEFT", ": Left+Right together"),
                                     ("LEFT", "LEFT", ""), ("RIGHT", "RIGHT", ""),
                                     ("UP", "UP", ""), ("DOWN", "DOWN", "")])
def test_overlapping_holds_on_one_axis(a, b, why):
    s = new()
    s.chart.hold(a, beat=4, beats=4)
    s.chart.hold(b, beat=7.5, beats=4)
    assert problems(s) == [f"beat 7.5: hold {b} overlaps the {a} hold at beat 4 (ends at beat 8){why}"]


def test_overlapping_holds_on_different_axes_are_fine():
    s = new()
    s.chart.hold("UP", beat=4, beats=8)
    s.chart.hold("LEFT", beat=4, beats=2)        # starts together
    s.chart.hold("RIGHT", beat=6, beats=2)       # after LEFT, still inside UP
    s.chart.hold("DOWN", beat=12, beats=4)
    s.chart.hold("RIGHT", beat=10, beats=4)      # across the UP -> DOWN change
    s.chart.note("A", beat=5, sound=S)
    s.chart.note("B", beat=7, sound=S)
    s.chart.note("A", beat=11, sound=S)
    s.chart.note("B", beat=13, sound=S)
    s.chart.note("A", beat=14, sound=S)          # RIGHT ended (end excluded)
    notes = [e.combo for e in check(s) if e.kind == "note"]
    U, D, L, R, A, B = (PAD[k] for k in ("UP", "DOWN", "LEFT", "RIGHT", "A", "B"))
    assert notes == [U | L | A, U | R | B, U | R | A, D | R | B, D | A]


def test_hold_overlapping_a_later_one_is_found():
    # Not only neighbours: a long hold overlaps holds that come after a short one.
    s = new()
    s.chart.hold("LEFT", beat=0, beats=16)
    s.chart.hold("UP", beat=2, beats=1)
    s.chart.hold("RIGHT", beat=4, beats=1)
    assert problems(s) == ["beat 4: hold RIGHT overlaps the LEFT hold at beat 0 (ends at beat 16): "
                           "Left+Right together"]


def test_zero_length_hold():
    s = new()
    s.chart.hold("UP", beat=4, beats=0)
    assert "too short" in problems(s)[0]


def test_all_four_buttons_at_once():
    s = new()
    for b in ("SELECT", "START", "B", "A"):
        s.chart.note(b, beat=16, sound=S)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ChartWarning)
        assert problems(s) == ["beat 16: all four buttons at once "
                               "(A+B+SELECT+START is the soft-reset combo)"]


@pytest.mark.parametrize("pair", [("SELECT", "B"), ("START", "B"), ("SELECT", "A"), ("START", "A")])
def test_non_neighbour_chord_warns(pair):
    s = new()
    for b in pair:
        s.chart.note(b, beat=5, sound=S)
    with pytest.warns(ChartWarning, match="beat 5: chord .* not on neighbouring"):
        check(s)


@pytest.mark.parametrize("pair", [("SELECT", "START"), ("B", "A")])
def test_neighbour_chord_is_fine(pair):
    s = new()
    for b in pair:
        s.chart.note(b, beat=5, sound=S)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check(s)


def test_three_button_chord_warns():
    s = new()
    for b in ("START", "B", "A"):
        s.chart.note(b, beat=1, sound=S)
    with pytest.warns(ChartWarning):
        check(s)


def test_held_direction_is_added_to_button_notes():
    s = new()
    s.chart.hold("DOWN", beat=12, beats=4)
    s.chart.note("B", beat=12, sound=S)          # pressed with the hold
    s.chart.note("LEFT+B", beat=14, sound=S)     # during it (and a LEFT tap)
    s.chart.note("A", beat=16, sound=S)          # hold is over
    notes = [e for e in check(s) if e.kind == "note"]
    assert [n.combo for n in notes] == [0x82, 0x20, 0xA2, 0x01]
    assert [n.written for n in notes] == [0x02, 0x20, 0x22, 0x01]


def test_same_frame_tap_is_added_to_button_notes():
    s = new()
    s.chart.tap("UP", beat=10)
    s.chart.note("A", beat=10, sound=S)
    assert [e.combo for e in check(s)] == [0x40, 0x41]


@pytest.mark.parametrize("d", ["LEFT", "RIGHT"])
def test_left_right_hold_adds_its_direction(d):
    s = new()
    s.chart.hold(d, beat=4, beats=4)
    s.chart.note("SELECT", beat=4, sound=S)      # pressed with the hold
    s.chart.note("UP+B", beat=5, sound=S)        # other axis: fine
    s.chart.tap("DOWN", beat=6)                  # a tap of the other axis: stored as written
    s.chart.note("A", beat=7.75, sound=S)
    s.chart.note("START", beat=8, sound=S)       # end frame excluded
    events = [(e.kind, e.combo) for e in check(s)]
    X = PAD[d]
    assert events == [("hold", X), ("note", X | PAD["SELECT"]),
                      ("note", PAD["UP"]), ("note", X | PAD["UP"] | PAD["B"]),   # + its UP tap
                      ("note", PAD["DOWN"]), ("note", X | PAD["A"]), ("note", PAD["START"])]
    lines = s.compile().splitlines()
    assert any(f"B (+{d})" in l for l in lines)


@pytest.mark.parametrize("d,other", [("LEFT", "RIGHT"), ("RIGHT", "LEFT")])
def test_opposite_direction_inside_a_left_right_hold(d, other):
    s = new()
    s.chart.hold(d, beat=4, beats=4)
    s.chart.note(f"{other}+A", beat=5, sound=S)
    s.chart.tap(other, beat=6)
    s.chart.tap(d, beat=7)
    s.chart.tap(other, beat=4)                   # with the hold's start
    s.chart.note("B", beat=8, sound=S)
    s.chart.tap(other, beat=8)                   # at the end frame: fine
    p = problems(s)
    assert p == [f"beat 5: note {other}+A (with {d} held): Left+Right together",
                 f"beat 6: tap {other} inside the {d} hold from beat 4: Left+Right together",
                 f"beat 7: tap {d} while the {d} hold from beat 4 is held",
                 f"beat 4: tap {other} inside the {d} hold from beat 4: Left+Right together"]


def test_tap_of_the_held_direction_at_the_hold_start():
    s = new()
    s.chart.hold("LEFT", beat=4, beats=4)
    s.chart.tap("LEFT", beat=4)
    assert problems(s) == ["beat 4: tap LEFT while the LEFT hold from beat 4 is held"]


def test_opposite_direction_inside_a_hold():
    s = new()
    s.chart.hold("UP", beat=4, beats=4)
    s.chart.note("DOWN+A", beat=5, sound=S)
    s.chart.tap("DOWN", beat=6)
    s.chart.tap("UP", beat=7)
    p = problems(s)
    assert p[0] == "beat 5: note DOWN+A (with UP held): Up+Down together"
    assert p[1].startswith("beat 6: tap DOWN inside the UP hold from beat 4: Up+Down")
    assert p[2].startswith("beat 7: tap UP while the UP hold from beat 4 is held")


def test_duplicate_note():
    s = new()
    s.chart.note("A", beat=3, sound=S)
    s.chart.note("A", beat=3, sound=S)
    assert problems(s) == ["beat 3: A appears twice at the same frame"]


def test_bad_keysound_combo():
    s = new()
    s.keysounds.at(beat=2).set("B+A", S).set("UP+DOWN", S)
    assert problems(s) == ["beat 2: keysound B+A has more than one button",
                           "beat 2: keysound UP+DOWN: Up+Down together"]


def test_all_problems_are_reported_at_once():
    s = new()
    s.chart.note("UP+DOWN+A", beat=1, sound=S)
    s.chart.note("B+A", beat=2, sound=S)
    s.chart.hold("B+A", beat=3, beats=1)
    with pytest.raises(ChartError) as e:
        s.build()
    assert len(e.value.problems) == 3
    assert "chart has 3 problem(s)" in str(e.value)


def test_events_sorted_by_frame_and_chart_end_last():
    s = new()
    s.chart.note("A", beat=8, sound=S)
    s.chart.hold("UP", beat=2, beats=2, sound=S)
    s.chart.note("SELECT", beat=0.5, sound=S)
    s.keysounds.at(beat=2).set("B", S)
    s.chart.note("B", beat=2, sound=S)
    events = check(s)
    assert [e.frame for e in events] == sorted(e.frame for e in events)
    assert [e.kind for e in events] == ["note", "keysound", "hold", "note", "note"]
    lines = [l.split(";")[0].strip() for l in s.compile().splitlines()]
    chart = lines[lines.index("T_Chart:") + 1:]
    chart = [l for l in chart if l]
    assert chart[-1] == f"chart_end {s.build().length}"
    assert len(chart) == 6


# --- each lane on its own: a combination note's D-pad part is a tap ---------------

def test_combination_note_gets_a_silent_tap():
    s = new()
    s.chart.note("LEFT+B", beat=4, sound=S)
    tap, note = check(s)
    assert (tap.kind, tap.combo, tap.part_of, tap.sound) == ("note", PAD["LEFT"], 0x22, SILENT)
    assert (note.combo, note.written) == (0x22, 0x22)
    assert any("LEFT (D-pad part of LEFT+B), silent" in l for l in s.compile().splitlines())


def test_diagonal_combination_note_gets_a_diagonal_tap():
    s = new()
    s.chart.note("UP+LEFT+A", beat=4, sound=S)
    tap, note = check(s)
    assert tap.combo == PAD["UP"] | PAD["LEFT"] and note.combo == 0x61


def test_a_chord_of_combination_notes_shares_one_tap():
    s = new()
    s.chart.note("LEFT+B", beat=4, sound=S)
    s.chart.note("UP+A", beat=4, sound=S)
    events = check(s)
    taps = [e for e in events if not e.combo & 0x0F]
    assert [t.combo for t in taps] == [PAD["UP"] | PAD["LEFT"]]
    assert sorted(e.combo for e in events if e.combo & 0x0F) == [0x61, 0x62]


def test_no_extra_tap_for_a_written_tap_or_a_held_direction():
    s = new()
    s.chart.tap("LEFT", beat=4)
    s.chart.note("LEFT+A", beat=4, sound=S)      # the written tap is its D-pad part
    s.chart.hold("RIGHT", beat=8, beats=2)
    s.chart.note("RIGHT+B", beat=8, sound=S)     # on the hold head
    s.chart.note("RIGHT+A", beat=9, sound=S)     # during the hold
    events = check(s)
    assert [(e.kind, e.combo) for e in events] == [
        ("note", PAD["LEFT"]), ("note", 0x21), ("hold", PAD["RIGHT"]), ("note", 0x12), ("note", 0x11)]
    assert not any(e.part_of for e in events)


def test_combination_note_against_the_held_direction_makes_no_tap():
    s = new()
    s.chart.hold("LEFT", beat=4, beats=4)
    s.chart.note("RIGHT+A", beat=5, sound=S)
    assert problems(s) == ["beat 5: note RIGHT+A (with LEFT held): Left+Right together"]
