"""Core: boot, interrupts and the song clock."""


def test_vblank_counter_runs(emu):
    before = emu.read16("hFrameCounter")
    emu.run(60)
    assert emu.read16("hFrameCounter") - before in range(58, 62)


def test_song_clock_runs(emu):
    emu.start_song("TestDemo")
    before = emu.read16("wSongFrame")
    emu.run(60)
    assert emu.read16("wSongFrame") - before in range(58, 62)


def test_double_speed(emu):
    assert emu.io(0xFF4D) & 0x80, "CPU should run in CGB double speed"


def test_song_list_has_songs(emu):
    count = emu.pb.memory[emu.addr("SongList")]
    assert count >= 1


def test_debug_start_song_resets_clock(emu):
    emu.run(100)
    emu.start_song("TestDemo", settle=0)
    emu.run(11)
    assert emu.read16("wSongFrame") < 12


def test_debug_go_to_each_screen(emu):
    for state in (4, 3, 0):   # options, title, song select
        emu.go_to(state)      # raises if the screen is never reached


def test_cartridge_has_battery_ram(rom):
    data = rom.read_bytes()
    assert data[0x147] == 0x1B, "MBC5+RAM+BATTERY"
    assert data[0x149] == 0x02, "8 KiB SRAM"


def test_demo_has_lead_in_and_tail(emu):
    """The hand-written TestDemo song gets the same 2 s of silence at both ends
    as the songc songs: the music starts at the lead and stops 2 s before
    the song ends."""
    import numpy as np
    emu.start_song("TestDemo", settle=0)
    sound = []
    for _ in range(1800):
        emu.run(1)
        emu.pb.memory[emu.addr("wIdle")] = 0       # nothing is pressed here:
        emu.pb.memory[emu.addr("wIdleMiss")] = 0   # keep the auto-pause away
        s = emu.sound().astype(float)
        if len(s) and np.abs(s - s.mean()).max() > 5:
            sound.append(emu.read16("wSongFrame"))
        if emu.read("hGameState") == 2:            # STATE_RESULTS
            break
    end = emu.read16("wSongFrame")
    assert emu.read("hGameState") == 2, "song did not end"
    assert min(sound) >= 119, "music during the lead-in"
    assert end - max(sound) >= 119, "less than 2 s of silence at the end"
