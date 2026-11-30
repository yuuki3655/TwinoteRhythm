"""Menu sounds (AudioPlaySE, src/audio/audio.asm): which one each screen plays,
and that they outlive a screen change but never take a note of a song."""
import numpy as np
import pytest

from conftest import (BOOT_FRAMES, Emu, STATE_MENU, STATE_OPTIONS, STATE_PLAY, STATE_RESULTS,
                      STATE_TITLE)
from test_audio import PULSE1, pitch, pulse_period
from test_menu import CH_SFX, menu_songs, reload_menu, song_lead, write

NR51 = 0xFF25
MOVE, CHANGE, CONFIRM, BACK = range(4)
PITCH = {MOVE: "E_6", CHANGE: "A_5", CONFIRM: "C_5", BACK: "G_5"}
PERIODS = {pulse_period(pitch(name)): se for se, name in PITCH.items()}
SE_MAX_FRAMES = 18


def trig(emu):
    return emu.read("wAudioTrigCount")


def left(emu):
    return emu.read("wChannels", offset=CH_SFX)


def active(emu):
    return emu.read("wSEActive") != 0


def frames_of(emu, se):
    return emu.pb.memory[emu.addr("AudioMenuSounds") + 5 * se + 4]


def played(emu, *keys, frames=40):
    """Press keys: the menu sound that plays, or None. Pulse 1 is watched
    until one starts (wSEActive: not a note of the preview)."""
    assert not active(emu)
    emu.hold(*keys)
    se = None
    for f in range(frames):
        emu.run(1)
        if f == 1:
            emu.release(*keys)
        if active(emu):
            se = PERIODS[emu.read16("wAudioPeriod")]
            break
    emu.release(*keys)
    return se


def quiet(emu, frames=60):
    """Wait until no menu sound plays."""
    for _ in range(frames):
        if not active(emu):
            return
        emu.run(1)
    raise AssertionError("the menu sound doesn't end")


def wait_state(emu, state, frames=90):
    for _ in range(frames):
        if emu.read("hGameState") == state and emu.io(0xFF40) & 0x80:
            return
        emu.run(1)
    raise AssertionError(f"state {emu.read('hGameState')}, wanted {state}")


@pytest.fixture
def title(emu):
    emu.go_to(STATE_TITLE)
    emu.run(6)
    write(emu, "wTitleCursor", [0])
    return emu


@pytest.fixture
def opts(emu):
    write(emu, "wOptionsCursor", [0])
    emu.go_to(STATE_OPTIONS)
    emu.run(6)
    return emu


# --- the sounds -----------------------------------------------------------------

def test_table(emu):
    """Every sound is within its length and fades out by itself."""
    m, base = emu.pb.memory, emu.addr("AudioMenuSounds")
    assert len(PERIODS) == 4
    for se, name in PITCH.items():
        sweep, duty, env, note, frames = m[base + 5 * se:base + 5 * se + 5]
        assert note == pitch(name)
        assert 1 <= frames <= SE_MAX_FRAMES
        assert env >> 4 and not env & 8 and env & 7
        # the length cuts at most the last quarter of the fade
        fade = (env >> 4) * (env & 7) / 64 * 59.73
        assert frames >= 0.6 * fade


def test_boot_is_silent(rom):
    emu = Emu(rom)
    emu.run(BOOT_FRAMES + 60)
    assert emu.read("hGameState") == STATE_TITLE
    assert trig(emu) == 0 and not active(emu)
    emu.stop()


@pytest.mark.parametrize("key", ["UP", "DOWN"])
def test_a_sound_is_heard_and_ends(title, key):
    n = trig(title)
    assert played(title, key) == MOVE
    heard = []
    while active(title):
        title.run(1)
        heard.append(np.ptp(title.sound().astype(float)[:, 0]))
        assert len(heard) < 30
    assert max(heard) > 0
    assert trig(title) == (n + 1) & 0xFF, "one note"
    assert left(title) == 0
    title.run(3)
    sound = title.sound()
    assert (sound == sound[0]).all(), "silent again"


# --- which sound ----------------------------------------------------------------

@pytest.mark.parametrize("keys,state", [(("A",), STATE_MENU), (("START",), STATE_MENU),
                                        (("DOWN", "A"), STATE_OPTIONS)])
def test_title_confirm(title, keys, state):
    for k in keys[:-1]:
        assert played(title, k) == MOVE
        quiet(title)
    assert played(title, keys[-1]) == CONFIRM
    wait_state(title, state)


def test_title_other_keys_are_silent(title):
    for key in ("B", "SELECT", "LEFT", "RIGHT"):
        assert played(title, key, frames=8) is None


def test_song_select_sounds(emu):
    emu.run(20)
    for key in ("DOWN", "UP"):
        assert played(emu, key) == MOVE
        quiet(emu)
    for key in ("RIGHT", "LEFT"):
        assert played(emu, key) == CHANGE
        quiet(emu)
    assert played(emu, "B") == BACK
    wait_state(emu, STATE_TITLE)


def test_song_select_without_albums_has_no_album_sound(emu):
    write(emu, "wMenuDebugAll", [1])
    reload_menu(emu)
    entries = emu.pb.memory[emu.addr("SongAlbumsAll")]
    quiet(emu)
    se = played(emu, "RIGHT", frames=8)
    assert se == (CHANGE if entries > 1 else None)


def test_difficulty_sounds_only_if_it_changes(emu):
    """Select on every song: a sound exactly when wDifficulty changes."""
    results = set()
    for _ in menu_songs(emu):
        quiet(emu)
        before = emu.read("wDifficulty")
        se = played(emu, "SELECT", frames=8)
        changed = emu.read("wDifficulty") != before
        assert se == (CHANGE if changed else None)
        results.add(changed)
        quiet(emu)
        assert played(emu, "DOWN") == MOVE
    assert True in results


def test_options_sounds(opts):
    write(opts, "wSettingOffset", [0])
    write(opts, "wSettingSpeed", [5])
    for key in ("RIGHT", "LEFT"):
        assert played(opts, key) == CHANGE
        quiet(opts)
    assert played(opts, "DOWN") == MOVE
    quiet(opts)
    assert played(opts, "RIGHT") == CHANGE
    assert opts.read("wSettingSpeed") == 6
    quiet(opts)
    assert played(opts, "B") == BACK
    wait_state(opts, STATE_TITLE)


@pytest.mark.parametrize("item,var,limit,key,other", [
    (0, "wSettingOffset", 20, "RIGHT", "LEFT"), (0, "wSettingOffset", 256 - 20, "LEFT", "RIGHT"),
    (1, "wSettingSpeed", 9, "RIGHT", "LEFT"), (1, "wSettingSpeed", 1, "LEFT", "RIGHT")])
def test_options_at_the_limit_are_silent(opts, item, var, limit, key, other):
    write(opts, "wOptionsCursor", [item])
    write(opts, var, [limit])
    assert played(opts, key, frames=8) is None
    assert opts.read(var) == limit
    assert played(opts, other) == CHANGE
    assert opts.read(var) != limit


def test_options_items_without_a_value_are_silent(opts):
    write(opts, "wOptionsCursor", [2])
    assert played(opts, "RIGHT", frames=8) is None
    write(opts, "wOptionsCursor", [3])
    assert played(opts, "LEFT", frames=8) is None
    assert played(opts, "A") == BACK
    wait_state(opts, STATE_TITLE)


def test_calibration_sounds(opts):
    write(opts, "wOptionsCursor", [2])
    assert played(opts, "A") == CONFIRM
    for _ in range(60):                          # over before the first click
        if opts.read("wCalBeats"):
            break
        opts.run(1)
    assert opts.read("wCalBeats") == 1 and not active(opts)
    n = trig(opts)
    for _ in range(400):                         # the taps make no sound
        opts.press("A")
        opts.run(8)
        assert not active(opts)
        if opts.read("wCalState") == 2:
            break
    assert opts.read("wCalState") == 2 and trig(opts) == n
    opts.run(4)
    assert played(opts, "A") == CONFIRM
    quiet(opts)
    assert played(opts, "A") == CONFIRM          # again, and cancel
    quiet(opts)
    assert played(opts, "B") == BACK
    assert opts.read("wCalState") == 0


@pytest.mark.parametrize("key,state", [("A", STATE_MENU), ("START", STATE_MENU), ("B", STATE_PLAY)])
def test_results_sounds(emu, key, state):
    emu.go_to(STATE_RESULTS)
    emu.run(6)
    assert played(emu, key) == CONFIRM
    wait_state(emu, state)


# --- screen changes ---------------------------------------------------------------

def test_the_preview_waits_for_the_sound(title):
    """The confirm sound plays on over the screen change, uncut, and the
    preview starts right after it."""
    n = trig(title)
    assert played(title, "A") == CONFIRM
    wait_state(title, STATE_MENU)
    assert active(title) and left(title) > 0
    for _ in range(40):
        if not active(title):
            break
        assert not title.read("wPreviewOn") and trig(title) == (n + 1) & 0xFF
        last = left(title)
        title.run(1)
    assert last == 1, "cut short"
    for _ in range(8):
        if title.read("wPreviewOn"):
            break
        title.run(1)
    assert title.read("wPreviewOn")


def test_without_a_sound_the_preview_starts_at_once(emu):
    emu.go_to(STATE_TITLE)
    emu.run(10)
    emu.go_to(STATE_MENU)
    emu.run(2)
    assert emu.read("wPreviewOn")


def test_back_to_the_title_rings_out(emu):
    emu.run(20)
    assert played(emu, "B") == BACK
    wait_state(emu, STATE_TITLE)
    assert active(emu)
    quiet(emu)
    emu.run(3)
    sound = emu.sound()
    assert (sound == sound[0]).all()


@pytest.mark.parametrize("key", ["A", "B"])
def test_a_sound_is_centered_whatever_the_preview_pans(emu, key):
    """The song's panning doesn't carry over to the screen change's sound."""
    emu.run(20)
    write(emu, "wMusicPan", [0x21])
    write(emu, "wPanDirty", [1])
    emu.run(1)
    assert played(emu, key) is not None
    assert emu.io(NR51) == 0xFF


def timeline(emu, first, last):
    """(song frame, notes triggered on each channel since, periods)."""
    for _ in range(300):
        if emu.read16("wSongFrame") == first:
            break
        emu.run(1)
    assert emu.read16("wSongFrame") == first
    base = emu.read("wAudioTrigCount", 4)
    out = []
    for frame in range(first + 1, last + 1):
        emu.run(1)
        assert emu.read16("wSongFrame") == frame
        now = emu.read("wAudioTrigCount", 4)
        out.append((frame, [(n - b) & 0xFF for n, b in zip(now, base)],
                    emu.read("wAudioPeriod", 8)))
    return out


def test_starting_a_song_is_the_same_with_the_sound(emu):
    """It rings out in the lead-in; from there the song is as without it."""
    emu.run(20)
    starts = emu.read("wSongStarts")
    assert played(emu, "A") == CONFIRM
    for _ in range(120):
        emu.run(1)
        if emu.read("wSongStarts") != starts:
            break
    assert emu.read("hGameState") == STATE_PLAY
    index = emu.read("wCurrentSong")
    lead = song_lead(emu, index)
    assert lead > SE_MAX_FRAMES
    assert active(emu) and left(emu) > 0, "not cut by the song"
    quiet(emu)
    assert 0 <= emu.read16("wSongFrame") <= SE_MAX_FRAMES
    end = 60                                     # before the misses pause the game
    with_sound = timeline(emu, lead - 10, lead + end)
    starts = emu.read("wSongStarts")
    write(emu, "wDebugStartSong", [index + 1])
    for _ in range(120):
        emu.run(1)
        if emu.read("wSongStarts") != starts:
            break
    assert emu.read("wSongStarts") != starts
    assert not active(emu)
    without = timeline(emu, lead - 10, lead + end)
    assert [t[:2] for t in with_sound] == [t[:2] for t in without]
    assert sum(without[-1][1]) > 4, "the song plays"


@pytest.mark.parametrize("frames", [1, SE_MAX_FRAMES])
def test_a_song_without_a_lead_in_cuts_the_sound(emu, frames):
    """It would hide the first note."""
    write(emu, "wSEActive", [0xFF])
    write(emu, "wChannels", [frames], offset=CH_SFX)
    emu.start_song("TestAudioPitch", settle=0)
    lead = song_lead(emu, emu.song_index("TestAudioPitch"))
    assert lead == 0
    assert not active(emu) and left(emu) == 0
    for _ in range(lead + 4):
        if emu.read16("wSongFrame") == lead and emu.read("wAudioPlaying"):
            break
        emu.run(1)
    assert emu.read16("wAudioPeriod") == pulse_period(pitch("A_4")), "the first note plays"


def test_a_keysound_replaces_a_menu_sound(emu):
    emu.run(20)
    assert played(emu, "DOWN") == MOVE
    emu.start_song("TestAudioSfx", settle=0)
    write(emu, "wSEActive", [0xFF])
    write(emu, "wChannels", [10], offset=CH_SFX)
    write(emu, "wAudioDebugSound", [0])          # C_6 on pulse 1, 15 frames
    write(emu, "wAudioDebugRequest", [1])
    emu.run(2)
    assert not active(emu), "a stop would cut it again"
    assert left(emu) > 10
    write(emu, "wAudioDebugCmd", [3])            # AudioStopSong
    emu.run(2)
    assert left(emu) == 0
