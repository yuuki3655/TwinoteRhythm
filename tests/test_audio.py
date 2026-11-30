"""Audio driver: pitch table, timing, bytecode flow, instruments, player
sounds, pause/resume and stop. Test songs: songs/test_audio_*.asm.

Debug hooks (src/audio/audio.asm):
  wAudioTrigCount[ch]  +1 on every note trigger (music or player sound)
  wAudioPeriod[ch]     last period written (noise: NR43)
  wAudioDebugSound/Request: AudioPlaySound(ID) from AudioUpdate
  wAudioDebugCmd       1 pause, 2 resume, 3 stop
"""
import pytest

NR10, NR11, NR12 = 0xFF10, 0xFF11, 0xFF12
NR21, NR22 = 0xFF16, 0xFF17
NR30, NR32 = 0xFF1A, 0xFF1C
NR42, NR43 = 0xFF21, 0xFF22
NR51, NR52 = 0xFF25, 0xFF26
WAVE_RAM = 0xFF30

PULSE1, PULSE2, WAVE, NOISE = range(4)


def pitch(name: str) -> int:
    """'A_4' / 'Cs5' -> song.inc pitch number."""
    names = ["C_", "Cs", "D_", "Ds", "E_", "F_", "Fs", "G_", "Gs", "A_", "As", "B_"]
    return (int(name[2]) - 2) * 12 + names.index(name[:2])


def freq(n: int) -> float:
    return 440.0 * 2 ** ((n - pitch("A_4")) / 12)


def pulse_period(n: int) -> int:
    return round(2048 - 131072 / freq(n))


def wave_period(n: int) -> int:
    return round(2048 - 65536 / freq(n))


# --- helpers ----------------------------------------------------------------

def frame(emu) -> int:
    return emu.read16("wSongFrame")


def trig(emu, ch: int) -> int:
    return emu.read("wAudioTrigCount", offset=ch)


def period(emu, ch: int) -> int:
    return emu.read16("wAudioPeriod", offset=2 * ch)


def channel_on(emu, ch: int) -> bool:
    return bool(emu.io(NR52) & (1 << ch))


def begin(emu, name: str):
    """Start a song and stop right after the update that played frame 0."""
    emu.start_song(name, settle=0)
    for _ in range(6):
        if emu.read("wAudioPlaying") and frame(emu) == 0:
            return
        emu.run(1)
    raise AssertionError("song did not start")


def run_to(emu, target: int):
    """Run until wSongFrame == target (the update for that frame is done)."""
    assert frame(emu) <= target
    while frame(emu) < target:
        emu.run(1)
    assert frame(emu) == target


def record(emu, frames: int, ch: int):
    """Run frame by frame from the current state. Returns the list of
    (song frame, period) for every trigger on channel ch, plus the per-frame
    NR52 channel bit."""
    triggers, on = [], {}
    last = trig(emu, ch)
    for _ in range(frames):
        emu.run(1)
        t = trig(emu, ch)
        if t != last:
            assert (t - last) & 0xFF == 1, "more than one trigger in a frame"
            triggers.append((frame(emu), period(emu, ch)))
            last = t
        on[frame(emu)] = channel_on(emu, ch)
    return triggers, on


def request_sound(emu, sound_id: int):
    """AudioPlaySound(sound_id) on the next update, as the playfield would
    call it from the main loop right after that VBlank."""
    emu.pb.memory[emu.addr("wAudioDebugSound")] = sound_id
    emu.pb.memory[emu.addr("wAudioDebugRequest")] = 1


def command(emu, cmd: int):
    emu.pb.memory[emu.addr("wAudioDebugCmd")] = cmd


def silent(emu) -> bool:
    return not emu.sound().any()


# --- pitch table -------------------------------------------------------------

def test_period_table_matches_formula(emu):
    base = emu.addr("AudioPeriods")
    table = [emu.pb.memory[base + 2 * i] | emu.pb.memory[base + 2 * i + 1] << 8
             for i in range(72 + 12)]
    assert table[:72] == [pulse_period(n) for n in range(72)]
    # The wave channel reads entry n + 12 = its own true-pitch period.
    assert [table[n + 12] for n in range(72)] == [wave_period(n) for n in range(72)]
    assert table[pitch("A_4")] == 1750
    assert abs(131072 / (2048 - table[pitch("A_4")]) - 440) < 1
    assert table[pitch("C_2")] == 44 and table[pitch("B_7")] == 2015


def test_note_periods_on_every_channel(emu):
    begin(emu, "TestAudioPitch")
    assert period(emu, PULSE1) == pulse_period(pitch("A_4")) == 1750
    assert period(emu, PULSE2) == pulse_period(pitch("C_5"))
    assert period(emu, WAVE) == wave_period(pitch("A_4"))
    assert period(emu, NOISE) == 0x34
    assert emu.io(NR43) == 0x34
    assert emu.io(NR52) & 0x8F == 0x8F, "all four channels on"
    # duty_env lands in NRx1/NRx2
    assert emu.io(NR11) >> 6 == 1 and emu.io(NR12) == 0xF0
    assert emu.io(NR21) >> 6 == 3 and emu.io(NR22) == 0xA7
    assert emu.io(NR30) & 0x80 and (emu.io(NR32) >> 5) & 3 == 1
    run_to(emu, 10)
    assert period(emu, PULSE1) == pulse_period(pitch("C_2")) == 44
    assert period(emu, WAVE) == wave_period(pitch("C_2"))
    run_to(emu, 20)
    assert period(emu, PULSE1) == pulse_period(pitch("B_7")) == 2015
    assert period(emu, WAVE) == wave_period(pitch("B_7"))


# --- clock and timing --------------------------------------------------------

def test_song_clock_starts_at_frame_zero_with_its_notes(emu):
    emu.start_song("TestAudioTiming", settle=0)
    before = 0  # trigger counters reset at AudioStartSong
    seen = []
    for _ in range(4):
        seen.append((emu.read("wAudioPlaying"), frame(emu), trig(emu, PULSE1) - before))
        emu.run(1)
    # The song starts with wSongFrame = $FFFF; the first update makes it 0
    # and plays frame 0's note. ($FFFF itself may never be visible at a frame
    # boundary: StartSong redraws the playfield with interrupts off.)
    i = [s[1] for s in seen].index(0)
    assert seen[i][2] >= 1
    assert [s[1] for s in seen[i:]] == list(range(len(seen) - i))


def test_note_lengths_are_frame_exact(emu):
    begin(emu, "TestAudioTiming")
    trigs, on = record(emu, 300, PULSE1)
    frames = [0] + [f for f, _ in trigs]
    assert frames == [0, 1, 3, 10, 28, 283]
    periods = [p for _, p in trigs]
    assert periods == [pulse_period(pitch(n)) for n in ("D_4", "E_4", "F_4", "G_4", "A_4")]
    # rest 5 at frame 23: channel off for frames 23-27
    assert [on[f] for f in range(22, 29)] == [True, False, False, False, False, False, True]
    # end_channel at frame 293 silences the channel
    assert on[292] and not on[293] and not on[299]


def test_loop_count_on_noise(emu):
    begin(emu, "TestAudioTiming")
    trigs, on = record(emu, 20, NOISE)
    assert [f for f, _ in trigs] == [3, 6, 9]      # plus frame 0
    assert all(p == 0x20 for _, p in trigs)
    assert on[11] and not on[12]


def test_loop_call_jump_tie(emu):
    begin(emu, "TestAudioFlow")
    assert period(emu, PULSE1) == pulse_period(pitch("C_4"))
    trigs, on = record(emu, 60, PULSE1)
    expected = [(4, "D_4"), (8, "C_4"), (12, "D_4"), (16, "C_4"), (20, "D_4"),
                (24, "A_4"), (27, "B_4"), (30, "E_4"), (40, "F_4"), (44, "G_4")]
    assert trigs == [(f, pulse_period(pitch(n))) for f, n in expected]
    assert on[47] and not on[48]


def test_endless_loop_without_wait_does_not_hang(emu):
    begin(emu, "TestAudioFlow")
    emu.run(30)
    assert frame(emu) == 30


# --- instruments ---------------------------------------------------------------

def test_sweep_envelope_pan(emu):
    begin(emu, "TestAudioInst")
    assert emu.io(NR10) & 0x7F == 0x15
    assert emu.io(NR11) >> 6 == 2 and emu.io(NR12) == 0xF0
    assert emu.io(NR51) & 0x11 == 0x01, "pulse 1 right only"
    assert emu.io(NR51) & 0x88 == 0x80, "noise left only"
    assert emu.io(NR51) & 0x44 == 0x44, "wave untouched (both)"
    assert emu.io(NR43) == 0x57 and emu.io(NR42) == 0xF3
    run_to(emu, 10)
    assert emu.io(NR10) & 0x7F == 0x00
    assert emu.io(NR12) == 0x82
    assert emu.io(NR51) & 0x11 == 0x11
    assert emu.io(NR43) == 0x21 and emu.io(NR42) == 0xC1


def test_wave_instruments_load_wave_ram(emu):
    begin(emu, "TestAudioInst")
    assert channel_on(emu, WAVE) and emu.io(NR30) & 0x80
    assert (emu.io(NR32) >> 5) & 3 == 1
    run_to(emu, 8)                                  # rest: DAC off
    assert not channel_on(emu, WAVE)
    assert [emu.io(WAVE_RAM + i) for i in range(16)] == [
        0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF,
        0xFE, 0xDC, 0xBA, 0x98, 0x76, 0x54, 0x32, 0x10]
    run_to(emu, 16)
    assert channel_on(emu, WAVE) and (emu.io(NR32) >> 5) & 3 == 2
    assert period(emu, WAVE) == wave_period(pitch("C_4"))
    run_to(emu, 24)
    assert not channel_on(emu, WAVE)
    assert [emu.io(WAVE_RAM + i) for i in range(16)] == [0xFF] * 8 + [0x00] * 8


# --- player sounds -------------------------------------------------------------

def test_player_sound_takes_over_and_music_resumes(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 3)
    request_sound(emu, 0)            # C_6, 15 frames, duty 0
    other = trig(emu, PULSE2)
    trigs, on = record(emu, 40, PULSE1)
    start, p = trigs[0]
    assert start == 4 and p == pulse_period(pitch("C_6"))
    # The sound owns pulse 1 for 15 frames (4..18): music notes due at 10 are
    # skipped; at 19 the sound ends and the channel is silent until the next
    # music note at 20, which plays normally.
    assert all(on[f] for f in range(4, 19))
    assert not on[19]
    assert trigs[1] == (20, pulse_period(pitch("C_4")))
    assert trigs[2] == (30, pulse_period(pitch("E_4")))
    # Music clock and other channels never stopped.
    assert frame(emu) == 43
    assert trig(emu, PULSE2) == other


def test_music_reapplies_its_instrument_after_player_sound(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 1)
    request_sound(emu, 1)            # duty 3, 8 frames
    emu.run(1)
    assert emu.io(NR11) >> 6 == 3
    run_to(emu, 20)
    assert period(emu, PULSE1) == pulse_period(pitch("C_4"))
    assert emu.io(NR11) >> 6 == 2 and emu.io(NR12) == 0xF0


def test_new_player_sound_replaces_old_one(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 21)
    request_sound(emu, 0)            # 15 frames from 22
    run_to(emu, 25)
    request_sound(emu, 1)            # G_6, 8 frames from 26: ends at 34
    trigs, on = record(emu, 20, PULSE1)
    assert trigs[0] == (26, pulse_period(pitch("G_6")))
    assert all(on[f] for f in range(26, 34))
    assert not on[34] and not on[39]
    assert trigs[1] == (40, pulse_period(pitch("C_4")))


def test_player_sound_on_wave_channel_restores_music_wave(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 1)
    request_sound(emu, 2)            # wave, 6 frames from 2 -> ends at 8
    emu.run(1)
    assert period(emu, WAVE) == wave_period(pitch("C_5"))
    assert (emu.io(NR32) >> 5) & 3 == 2
    run_to(emu, 8)
    assert not channel_on(emu, WAVE)
    assert [emu.io(WAVE_RAM + i) for i in range(16)] == [0xF0] * 8 + [0x0F] * 8
    run_to(emu, 20)                  # music note: reloads its own wave
    assert channel_on(emu, WAVE) and (emu.io(NR32) >> 5) & 3 == 1
    run_to(emu, 32)                  # music rest
    assert [emu.io(WAVE_RAM + i) for i in range(16)] == [
        0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF,
        0xFE, 0xDC, 0xBA, 0x98, 0x76, 0x54, 0x32, 0x10]


def test_player_sound_on_noise(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 5)
    request_sound(emu, 3)            # NR43 $33, 5 frames
    emu.run(1)
    assert emu.io(NR43) == 0x33 and emu.io(NR42) == 0xF1
    assert channel_on(emu, NOISE)
    run_to(emu, 10)
    assert channel_on(emu, NOISE)
    run_to(emu, 11)
    assert not channel_on(emu, NOISE)


def off_sound_plays(emu):
    request_sound(emu, 0xFF)         # SOUND_NONE
    emu.run(1)
    assert emu.io(NR43) == 0x55 and channel_on(emu, NOISE)
    emu.run(1)
    assert not silent(emu)
    emu.run(4)
    assert channel_on(emu, NOISE)
    emu.run(1)                       # 6 frames
    assert not channel_on(emu, NOISE)


def test_off_sound_during_song(emu):
    begin(emu, "TestAudioSfx")
    off_sound_plays(emu)


def test_off_sound_without_song(emu):
    begin(emu, "TestAudioSfx")
    command(emu, 3)
    emu.run(2)
    assert not emu.read("wAudioPlaying")
    off_sound_plays(emu)


def test_sound_table_entry_ignored_without_song(emu):
    begin(emu, "TestAudioSfx")
    command(emu, 3)
    emu.run(2)
    before = [trig(emu, ch) for ch in range(4)]
    request_sound(emu, 0)
    emu.run(2)
    assert [trig(emu, ch) for ch in range(4)] == before


# --- pause / resume / stop -----------------------------------------------------

def test_pause_freezes_and_silences_resume_continues(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 15)
    assert not silent(emu)
    command(emu, 1)                  # pause (before the update for frame 16)
    emu.run(1)
    assert emu.read("wAudioPaused")
    paused_at = frame(emu)
    assert paused_at == 15
    counts = [trig(emu, ch) for ch in range(4)]
    emu.run(1)
    for _ in range(60):
        emu.run(1)
        assert frame(emu) == paused_at
        assert emu.io(NR51) == 0
        assert silent(emu)
    assert [trig(emu, ch) for ch in range(4)] == counts
    command(emu, 2)                  # resume
    emu.run(1)
    assert frame(emu) == 16
    assert emu.io(NR51) == 0xFF
    emu.run(1)
    assert not silent(emu)
    # The music schedule continues as if nothing happened: E_4 at 10 was
    # before the pause, C_4 is next at frame 20.
    trigs, _ = record(emu, 15, PULSE1)
    assert trigs == [(20, pulse_period(pitch("C_4"))), (30, pulse_period(pitch("E_4")))]


def test_sound_request_waits_while_paused(emu):
    begin(emu, "TestAudioSfx")
    command(emu, 1)
    emu.run(2)
    before = trig(emu, PULSE1)
    request_sound(emu, 0)
    emu.run(3)
    assert trig(emu, PULSE1) == before, "nothing plays while paused"
    command(emu, 2)
    emu.run(1)
    assert trig(emu, PULSE1) == before + 1


def test_stop_silences_and_stops_clock(emu):
    begin(emu, "TestAudioSfx")
    run_to(emu, 30)
    command(emu, 3)
    emu.run(1)
    assert not emu.read("wAudioPlaying")
    stopped_at = frame(emu)
    emu.run(10)
    assert frame(emu) == stopped_at
    assert emu.io(NR52) & 0x0F == 0
    assert silent(emu)


def test_restart_song_resets_clock_and_channels(emu):
    begin(emu, "TestAudioFlow")
    emu.run(50)
    begin(emu, "TestAudioFlow")
    assert period(emu, PULSE1) == pulse_period(pitch("C_4"))
    trigs, _ = record(emu, 10, PULSE1)
    assert trigs == [(4, pulse_period(pitch("D_4"))), (8, pulse_period(pitch("C_4")))]
