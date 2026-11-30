"""Sound table: dedup, IDs, limits."""
import pytest

from songc import SILENT, Noise, Pulse, Song, SongError, Wave
from songc.emit import SOUND_NONE, SOUND_SILENT


def song_with(*sounds):
    song = Song(name="T", title="T", bpm=120)
    for i, s in enumerate(sounds):
        song.chart.note("B" if i % 2 else "A", beat=i, sound=s)
    return song.build()


def test_identical_sounds_share_an_id():
    lead = Pulse(2, 0xF3)
    other = Pulse(2, 0xF3)                       # same voice, different object
    b = song_with(lead("E5"), lead("G5"), other("E5"), lead("E5", beats=1), lead("E5", frames=30))
    assert len(b.sounds) == 2
    assert b.sound_ids == [0, 1, 0, 0, 0]       # 1 beat at 120 BPM = 30 frames


def test_different_sounds_get_new_ids_in_order_of_use():
    lead = Pulse(2, 0xF3)
    b = song_with(lead("E5", beats=2), lead("E5"), Pulse(1, 0xF3)("E5"), lead("E5", channel="pulse2"))
    assert [s.id for s in b.sounds] == [0, 1, 2, 3]
    assert [s.frames for s in b.sounds] == [60, 30, 30, 30]


def test_sound_none_and_noise_and_wave():
    wave, kit = Wave(), Noise()
    b = song_with(None, kit("crash", beats=2), wave("E6"), wave("E6"), kit("c", beats=2))
    assert b.sound_ids == [SOUND_NONE, 0, 1, 1, 0]
    assert b.sounds[0].sound.value == 0x13 and b.sounds[0].frames == 60
    assert len(b.waves) == 1
    assert "sound CH_WAVE, E_6, 30, 1, $00, T_Wave0" in b.asm
    assert "chart_note 119, PAD_A, SOUND_NONE" in b.asm      # beat 0 after the lead-in


def test_sound_length_is_clamped():
    b = song_with(Pulse()("C4", beats=20))
    assert b.sounds[0].frames == 255
    with pytest.raises(ValueError):
        Pulse()("C4", frames=256)


def test_at_most_254_sounds():
    song = Song(name="T", title="T", bpm=60)
    lead = Pulse()
    for i in range(255):
        song.chart.note("A", beat=i, sound=lead(i % 72, frames=1 + i // 72))
    song.chart.note("B", beat=300, sound=SILENT)      # SILENT and None take no entry
    song.chart.note("B", beat=301, sound=None)
    with pytest.raises(SongError, match=r"more than 254 different sounds \(IDs \$FE and \$FF"):
        song.build()
    del song.chart.notes[254]
    b = song.build()
    assert len(b.sounds) == 254
    assert b.sound_ids[-3:] == [253, SOUND_SILENT, SOUND_NONE]
    assert b.sounds[-1].id == 253


def test_silent_everywhere_a_sound_goes():
    song = Song(name="T", title="T", bpm=120)
    song.chart.note("A", beat=1, sound=SILENT)
    song.chart.tap("LEFT", beat=2, sound=SILENT)
    song.chart.hold("UP", beat=3, beats=1, sound=SILENT)
    song.keysounds.at(beat=4).set("RIGHT", SILENT).set("DOWN+B", SILENT)
    b = song.build()
    assert b.sounds == [] and set(b.sound_ids) == {SOUND_SILENT}
    f = song.song_frame
    assert f"chart_note {f(1)}, PAD_A, SOUND_SILENT" in b.asm
    assert f"chart_note {f(2)}, PAD_LEFT, SOUND_SILENT" in b.asm
    assert f"chart_hold {f(3)}, {f(4)}, PAD_UP, SOUND_SILENT" in b.asm
    assert f"chart_keysound {f(4)}, PAD_RIGHT, SOUND_SILENT" in b.asm
    assert f"chart_keysound {f(4)}, PAD_DOWN | PAD_B, SOUND_SILENT" in b.asm
    assert "; beat 1: A, silent" in b.asm and "; beat 4: RIGHT plays silent" in b.asm
    # A silent event does not make the song longer.
    assert b.length == f(4) + song.tail_frames


def test_default_sounds_dpad_silent_buttons_off():
    song = Song(name="T", title="T", bpm=120)
    song.chart.note("B", beat=1)                     # button: off sound
    song.chart.note("LEFT+A", beat=2)                # button with D-pad: off sound,
                                                     # its LEFT tap (D-pad part): silent
    song.chart.note("UP", beat=3)                    # D-pad tap via note(): silent
    song.chart.tap("RIGHT", beat=4)                  # tap: silent
    song.chart.hold("DOWN", beat=5, beats=1)         # hold: silent
    song.chart.hold("LEFT", beat=7, beats=1)
    song.chart.tap("UP", beat=9, sound=None)         # explicit None: off sound
    song.chart.hold("RIGHT", beat=10, beats=1, sound=None)
    b = song.build()
    assert b.sound_ids == [SOUND_NONE, SOUND_SILENT, SOUND_NONE, SOUND_SILENT, SOUND_SILENT,
                           SOUND_SILENT, SOUND_SILENT, SOUND_NONE, SOUND_NONE]
    assert [e.sound for e in b.chart] == [None, SILENT, None, SILENT, SILENT, SILENT, SILENT,
                                          None, None]


def test_silent_is_a_singleton_and_bad_sounds_are_rejected():
    from songc.instruments import Silent
    assert Silent() is SILENT and repr(SILENT) == "SILENT"
    song = Song(name="T", title="T", bpm=120)
    for call in (lambda: song.chart.note("A", beat=1, sound="C5"),
                 lambda: song.chart.hold("UP", beat=1, beats=1, sound=1),
                 lambda: song.keysounds.at(beat=0).set("A", "SILENT")):
        with pytest.raises(SongError, match="SILENT or None"):
            call()


def test_keysound_sounds_are_in_the_table():
    song = Song(name="T", title="T", bpm=120)
    lead = Pulse()
    song.keysounds.at(beat=32).set("DOWN+A", lead("A3")).set("LEFT+B", None)
    b = song.build()
    assert "chart_keysound 1075, PAD_DOWN | PAD_A, 0" in b.asm     # 119 + 956
    assert "chart_keysound 1075, PAD_LEFT | PAD_B, SOUND_NONE" in b.asm
