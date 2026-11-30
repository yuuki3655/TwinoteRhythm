"""Auto notes: in every chart, the notes of a player part (song.part) that no
from_track call of that chart turned into chart notes are played by the
game: they go into the chart's auto note list (chart_auto events)."""
import subprocess

import pytest

from conftest import ROOT, Bank, assemble
from songc import Noise, Pulse, Song, SongError, Wave
from songc.emit import CHART_SIZES

LEAD = 119
LANES = {"C5": "SELECT", "E5": "START", "G5": "B", "C6": "A"}


def make_song(**part_args):
    """A part of 8 quarter notes (beats 0-7) on pulse 1."""
    song = Song(name="Au", title="AU", bpm=120)
    lead = Pulse(duty=2, env=0xF3, name="lead")
    part = song.part(lead, name="tune", **part_args)
    part.notes("C5/4 E5 G5 C6 | G5 E5 C5 E5")
    return song, lead, part


def autos(b, difficulty="normal"):
    """(beat, sound description, frames) of a chart's auto notes."""
    c = b.chart_of(difficulty)
    return [(e.beat, b.sounds[sid].sound.desc, b.sounds[sid].frames)
            for e, sid in zip(c.autos, c.auto_ids)]


def test_a_chart_playing_every_note_has_no_auto_notes():
    song, _, part = make_song()
    song.chart.from_track(part, LANES)
    b = song.build()
    assert b.chart_of("normal").autos == []
    assert "song_autos" not in b.asm and "chart_auto" not in b.asm


def test_notes_left_out_by_from_track_are_auto_notes():
    song, _, part = make_song()
    # lane None leaves C5 out; beats 6-7 are outside [0, 6)
    song.chart.from_track(part, {**LANES, "C5": None}, end=6)
    b = song.build()
    frames = song.clock.duration(1)
    assert autos(b) == [(0, "lead C5", frames), (6, "lead C5", frames), (7, "lead E5", frames)]
    assert [e.frame for e in b.chart_of("normal").autos] == [LEAD + song.frame(x) for x in (0, 6, 7)]


def test_a_chart_that_never_calls_from_track_gets_every_note():
    song, lead, part = make_song()
    song.chart.from_track(part, LANES)
    song.chart_for("easy", level=1).note("A", beat=0, sound=lead("C6"))
    b = song.build()
    assert autos(b, "normal") == []
    # beat 0: EASY's own note there, on the same channel, is the one heard
    assert [beat for beat, _, _ in autos(b, "easy")] == list(range(1, 8))


def test_from_track_in_another_chart_does_not_count():
    song, _, part = make_song()
    song.chart.from_track(part, LANES, end=4)
    song.chart_for("hard").from_track(part, LANES)
    b = song.build()
    assert [beat for beat, _, _ in autos(b, "normal")] == [4, 5, 6, 7]
    assert autos(b, "hard") == []


def test_auto_sound_outside_every_call_is_the_plain_note():
    """A note no from_track call of the chart reaches (outside every call's
    start/end) is the part's own note: its instrument, its pitch, its length."""
    song = Song(name="Au", title="AU", bpm=120)
    lead = Pulse(duty=1, env=0xA2, name="lead")
    part = song.part(lead)
    part.notes("C5/2 E5/8 G5/8")
    song.chart.from_track(part, {"C5": "A"}, end=2, voice=Wave(), transpose=12)
    b = song.build()
    (e1, s1), (e2, s2) = zip(b.chart_of("normal").autos, b.chart_of("normal").auto_ids)
    snd = b.sounds[s1].sound
    assert (snd.channel, snd.value, snd.duty, snd.env) == (0, lead("E5").value, 1, 0xA2)
    assert b.sounds[s1].frames == song.clock.duration(0.5)
    assert b.sounds[s2].sound.desc == "lead G5" and e2.beat == 2.5


def test_a_note_left_out_takes_the_calls_voice_and_transpose():
    """Lane None: the auto note sounds as that from_track call would have
    made it (its voice, its transpose); dpad= changes nothing."""
    song = Song(name="Au", title="AU", bpm=120)
    lead = Pulse(duty=1, env=0xA2, name="lead")
    other = Wave(name="other")
    part = song.part(lead)
    part.notes("C5/2 E5/8 G5/8 A5/4")
    song.chart.from_track(part, {"C5": "A", "E5": None, "G5": None}, end=3,
                          voice=other, transpose=12, dpad="LEFT")
    song.chart.from_track(part, {"A5": None}, start=3, transpose=-12)
    b = song.build()
    c = b.chart_of("normal")
    got = [(e.beat, b.sounds[sid].sound.desc, b.sounds[sid].frames) for e, sid in zip(c.autos, c.auto_ids)]
    assert got == [(2, "other E6", song.clock.duration(0.5)), (2.5, "other G6", song.clock.duration(0.5)),
                   (3, "lead A4", song.clock.duration(1))]
    assert b.sounds[c.auto_ids[0]].sound == other("E6", beats=0.5)


def test_the_last_call_that_leaves_a_note_out_sets_its_sound():
    song, lead, part = make_song()                         # C5 E5 G5 C6 | G5 E5 C5 E5
    wave = Wave(name="wave")
    song.chart.from_track(part, lambda n: None, end=2, voice=wave)            # first: wave
    song.chart.from_track(part, lambda n: None, end=1, transpose=12)          # last for beat 0
    song.chart.from_track(part, LANES, start=2)
    assert [(beat, desc) for beat, desc, _ in autos(song.build())] == [(0, "lead C6"), (1, "wave E5")]


def test_a_note_left_out_but_played_by_another_call_is_no_auto_note():
    song, lead, part = make_song()
    song.chart.from_track(part, lambda n: None, voice=Wave())                 # leaves all out
    song.chart.from_track(part, LANES, start=4)                               # plays 4-7
    assert [beat for beat, _, _ in autos(song.build())] == [0, 1, 2, 3]


def test_left_out_in_another_chart_does_not_count():
    song, lead, part = make_song()
    song.chart.from_track(part, lambda n: None, transpose=12)
    for c in (song.chart, song.chart_for("easy")):         # (a chart needs a note)
        c.note("A", beat=10, sound=Pulse(channel="pulse2")("C5"))
    b = song.build()
    assert autos(b, "normal")[0][1] == "lead C6"
    assert autos(b, "easy")[0][1] == "lead C5"             # never passed to EASY's from_track


def test_a_left_out_note_transposed_out_of_range_is_an_error():
    song = Song(name="Au", title="AU", bpm=120)
    part = song.part(Pulse(), name="tune")
    part.notes("C5/4 B7/4")
    song.chart.from_track(part, {"C5": "A", "B7": None}, transpose=12)
    with pytest.raises(SongError, match="auto note tune B7.*beat 1: B7 transposed by 12"):
        song.build()
    song2 = Song(name="Au", title="AU", bpm=120)
    part2 = song2.part(Pulse(), name="tune", auto=False)  # no auto notes: no sound to make
    part2.notes("C5/4 B7/4")
    song2.chart.from_track(part2, {"C5": "A", "B7": None}, transpose=12)
    song2.build()


def test_drum_parts_have_auto_notes_too():
    song = Song(name="Au", title="AU", bpm=120)
    drums = Noise()
    kit = song.part(drums, name="kit")
    kit.notes("k/4 s k s")
    song.chart.from_track(kit, {"k": "A", "s": None})
    b = song.build()
    assert [(beat, desc) for beat, desc, _ in autos(b)] == [(1, "noise snare"), (3, "noise snare")]


def test_music_tracks_never_make_auto_notes():
    song, lead, part = make_song()
    song.chart.from_track(part, LANES)
    song.track("pulse2", Pulse(channel="pulse2")).notes("C3/1 G3")
    assert song.build().chart_of("normal").autos == []


def test_auto_false_turns_them_off():
    song, lead, part = make_song(auto=False)
    song.chart.note("A", beat=0, sound=lead("C5"))
    assert song.build().chart_of("normal").autos == []
    with pytest.raises(SongError, match="auto must be True or False"):
        Song(name="X", title="X", bpm=120).part(Pulse(), auto=1)


def test_a_chart_note_on_the_same_frame_and_channel_wins():
    """One channel plays one sound: a chart note (by hand, or from another
    track) starting on the auto note's frame with a sound on its channel
    leaves the auto note out; on another channel the auto note stays."""
    song, lead, part = make_song()
    song.chart.note("A", beat=0, sound=lead("C6"))                      # pulse 1
    song.chart.note("B", beat=1, sound=Pulse(channel="pulse2")("E5"))  # pulse 2
    song.chart.tap("UP", beat=2)                                        # silent
    song.chart.note("SELECT", beat=3)                                   # off sound: noise
    song.chart.from_track(part, LANES, start=4)
    assert [beat for beat, _, _ in autos(song.build())] == [1, 2, 3]


def test_one_auto_note_per_frame_and_channel():
    song, lead, part = make_song()
    harmony = song.part(lead, name="harmony")
    harmony.notes("E5/4")                                  # with the tune's C5, same channel
    bass = song.part(Pulse(channel="pulse2"), name="bass")
    bass.notes("C4/4")                                     # same frame, another channel
    b = song.build()
    first = [(desc, frames) for beat, desc, frames in autos(b) if beat == 0]
    assert [d for d, _ in first] == ["lead C5", "pulse d2 $F3 C4"]   # the first part's wins


def test_auto_notes_share_the_sound_table_and_set_the_length():
    song, lead, part = make_song()
    part.notes("C5/4")                                     # beat 8-9: after every chart note
    song.chart.from_track(part, LANES, end=8)
    b = song.build()
    assert autos(b) == [(8, "lead C5", song.clock.duration(1))]
    assert b.chart_of("normal").auto_ids == [b.chart_of("normal").sound_ids[0]]   # C5/4: same sound
    assert b.length == LEAD + song.frame(9) + song.tail_frames


def test_bank_size_counts_the_auto_note_lists():
    song, _, part = make_song()
    song.chart.from_track(part, LANES)
    full = song.build().size
    song2, _, part2 = make_song()
    song2.chart.from_track(part2, LANES, end=5)
    b = song2.build()
    chart_bytes = 3 * CHART_SIZES["note"]                 # the 3 notes it doesn't play
    assert b.size == full - chart_bytes + 3 * CHART_SIZES["auto"] + 3   # + chart_end


def test_the_lists_in_the_bank(tmp_path):
    song, lead, part = make_song()
    song.chart.from_track(part, LANES, end=6)              # NORMAL: auto 6, 7
    song.chart_for("easy", level=1).from_track(part, LANES, end=2)     # EASY: auto 2-7
    song.chart_for("hard", level=8).from_track(part, LANES)            # HARD: none
    b = song.build()
    lines = [l.strip() for l in b.asm.splitlines()]
    begin = next(i for i, l in enumerate(lines) if l.startswith("song_begin"))
    assert lines[begin - 2:begin] == ["song_autos NORMAL, Au_Autos", "song_autos EASY, Au_AutosEasy"]
    asm = tmp_path / "au.asm"
    asm.write_text(b.asm)
    rom, labels = assemble(asm, tmp_path)
    bank = Bank(rom, labels["Song_Au"])
    h = bank.header()
    addr = {d: labels[label] % 0x4000 + 0x4000 for d, label in
            (("normal", "Au_Autos"), ("easy", "Au_AutosEasy"))}
    assert h["autos"] == {"easy": addr["easy"], "normal": addr["normal"], "hard": 0}
    for d, beats in (("normal", [6, 7]), ("easy", [2, 3, 4, 5, 6, 7])):
        events = bank.chart(h["autos"][d])
        c = b.chart_of(d)
        assert events == [("auto", LEAD + song.frame(x), sid) for x, sid in zip(beats, c.auto_ids)] \
            + [("end", b.length)]
    # the charts themselves hold no auto notes
    for d in ("easy", "normal", "hard"):
        assert all(e[0] != "auto" for e in bank.chart(h["charts"][d][1]))


@pytest.mark.parametrize("text, error", [
    ("    song_autos EXPERT, X\n", "song_autos: EASY, NORMAL or HARD"),
    ("    song_autos EASY, X\n    song_begin X, \"X\", 120, 0, Y, 0, 0, 600\nY:\n",
     "auto notes for a chart the song doesn't have"),
])
def test_song_autos_macro_checks(tmp_path, text, error):
    asm = tmp_path / "bad.asm"
    asm.write_text('INCLUDE "song.inc"\n' + text)
    r = subprocess.run(["rgbasm", "-I", str(ROOT / "src/include"), "-o", str(tmp_path / "x.o"), str(asm)],
                       capture_output=True, text=True)
    assert r.returncode != 0 and error in r.stderr
