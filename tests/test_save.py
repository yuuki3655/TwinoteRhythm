"""Save module (src/save/save.asm): battery-backed cartridge RAM.

PyBoy notes (checked against PyBoy 2.9):
- Cartridge RAM starts zeroed. It is loaded from `<rom>.ram` only if that file
  exists and written back only by `stop(save=True)`; the harness stops with
  save=False, so nothing persists between Emu instances. To simulate a power
  cycle, a test copies the SRAM bytes into a new Emu before it boots.
- `pb.memory[0, addr]` reads/writes cartridge RAM bank 0 directly (ignoring
  the enable register); `pb.memory[addr]` goes through the MBC and reads $FF
  while SRAM is disabled, which is how the tests check it is switched off.

The tests call the save routines through a PyBoy hook on the main loop: the
hook (right after its `halt`) pushes the return address, loads A and jumps
to the routine.
"""
import binascii
import random

import pytest

from conftest import BOOT_FRAMES, ROM, Emu

SAVE_A, SAVE_B = 0xA000, 0xA400
SLOTS, SLOT_SIZE = 64, 12
SB_SLOTS = 16
SB_DATA_SIZE = SB_SLOTS + SLOTS * SLOT_SIZE
SB_SIZE = SB_DATA_SIZE + 2
OK, RESTORED, FRESH = 0, 1, 2
SONGHDR_TITLE, SONGHDR_BPM, SONGHDR_LENGTH = 5, 21, 31
CLEARED, FULL_COMBO = 1, 2
EASY, NORMAL, HARD = 0, 1, 2                # DIFF_*


class SaveEmu(Emu):
    def __init__(self, rom=ROM, sram=None):
        super().__init__(rom)
        if sram is not None:                # before boot: SaveInit sees it
            for i, v in enumerate(sram):
                self.pb.memory[0, 0xA000 + i] = v
        self._call = None
        self._state = "idle"
        # right after the main loop's halt (a hook on the halt itself stalls PyBoy)
        self.pb.hook_register(0, self.addr("MainLoop") + 1, self._hook, None)
        self.run(BOOT_FRAMES)

    def _hook(self, _):
        if self._state == "running":
            self._state = "done"
        if self._call is None:
            return
        name, a, c = self._call
        self._call = None
        rf = self.pb.register_file
        sp = (rf.SP - 2) & 0xFFFF
        self.pb.memory[sp] = rf.PC & 0xFF   # return to the main loop
        self.pb.memory[sp + 1] = rf.PC >> 8
        rf.SP = sp
        rf.A = a
        rf.C = c
        rf.PC = self.addr(name)
        self._state = "running"

    def call(self, name, a=0, c=NORMAL):
        """Run a routine from the main loop (between frames) and wait for it."""
        self._call = (name, a, c)
        self._state = "idle"
        for _ in range(60):
            self.run(1)
            if self._state == "done":
                return
        raise AssertionError(f"{name} did not return")

    # SRAM
    def sram(self, addr, n=1):
        if n == 1:
            return self.pb.memory[0, addr]
        return [self.pb.memory[0, addr + i] for i in range(n)]

    def poke_sram(self, addr, values):
        for i, v in enumerate(values):
            self.pb.memory[0, addr + i] = v

    def dump(self):
        return self.sram(0xA000, 0x800)

    def sram_enabled(self):
        return self.pb.memory[0xA000] != 0xFF  # A starts with "R" when enabled

    # API
    def settings(self):
        off = self.read("wSettingOffset")
        return (off + 128) % 256 - 128, self.read("wSettingSpeed")

    def write_settings(self, offset, speed):
        self.pb.memory[self.addr("wSettingOffset")] = offset & 0xFF
        self.pb.memory[self.addr("wSettingSpeed")] = speed
        self.call("SaveWriteSettings")

    def read_record(self, index, diff=NORMAL):
        self.call("SaveReadRecord", index, diff)
        r = self.read("wSaveRecord", 8)
        return {"score": bcd_value(r[0:4]), "rank": r[4], "flags": r[5],
                "plays": r[6] | r[7] << 8}

    def write_result(self, index, score, rank, flags, diff=NORMAL):
        base = self.addr("wSaveRecord")
        for i, v in enumerate(bcd_bytes(score) + [rank, flags, 0, 0]):
            self.pb.memory[base + i] = v
        self.call("SaveWriteResult", index, diff)

    def header(self, index):
        base = self.addr("SongList")
        e = base + 1 + 3 * index
        bank = self.pb.memory[e]
        addr = self.pb.memory[e + 1] | self.pb.memory[e + 2] << 8
        return [self.pb.memory[bank, addr + i] for i in range(33)]

    def song_count(self):
        return self.pb.memory[self.addr("SongList")]


def bcd_bytes(n):
    s = f"{n:08d}"
    return [int(s[6 - 2 * i]) << 4 | int(s[7 - 2 * i]) for i in range(4)]


def bcd_value(b):
    return sum(((x >> 4) * 10 + (x & 15)) * 100 ** i for i, x in enumerate(b))


def song_id(header, diff=NORMAL):
    """Title, BPM, length, then the difficulty unless NORMAL (save.asm)."""
    data = bytes(header[SONGHDR_TITLE:SONGHDR_BPM + 2] + header[SONGHDR_LENGTH:SONGHDR_LENGTH + 2])
    if diff != NORMAL:
        data += bytes([diff])
    return binascii.crc_hqx(data, 0xFFFF) or 1


def checksum(block):
    s1, s2 = 0x5A, 0xA5
    for b in block[:SB_DATA_SIZE]:
        s1 = (s1 + b) & 0xFF
        s2 = (s2 + s1) & 0xFF
    return s1 | s2 << 8


def block_valid(block):
    return (bytes(block[:5]) == b"RSAV\x01"
            and checksum(block) == block[SB_DATA_SIZE] | block[SB_DATA_SIZE + 1] << 8)


def slots(block):
    """song ID -> (record bytes, stamp) for the used slots."""
    out = {}
    for i in range(SLOTS):
        s = block[SB_SLOTS + i * SLOT_SIZE:SB_SLOTS + (i + 1) * SLOT_SIZE]
        sid = s[0] | s[1] << 8
        if sid:
            out[sid] = (s[2:10], s[10] | s[11] << 8)
    return out


def fix_checksum(dump):
    """Recompute copy A's checksum and copy it to B (a valid save)."""
    a = dump[:SB_SIZE]
    c = checksum(a)
    a[SB_DATA_SIZE], a[SB_DATA_SIZE + 1] = c & 0xFF, c >> 8
    dump[:SB_SIZE] = a
    dump[0x400:0x400 + SB_SIZE] = a
    return dump


@pytest.fixture
def boot(rom):
    emus = []

    def make(**kw):
        kw.setdefault("rom", rom)
        e = SaveEmu(**kw)
        emus.append(e)
        return e
    yield make
    for e in emus:
        e.stop()


# --- boot / fresh save ------------------------------------------------------------

def test_fresh_sram_gets_defaults(boot):
    e = boot()
    assert e.read("wSaveStatus") == FRESH
    assert e.settings() == (0, 5)
    a = e.sram(SAVE_A, SB_SIZE)
    assert block_valid(a)
    assert a[5:7] == [0, 5]                         # offset 0, speed 5
    assert slots(a) == {}
    assert e.sram(SAVE_B, SB_SIZE) == a             # backup copy
    assert not e.sram_enabled()


def test_garbage_sram_gets_defaults(boot):
    rnd = random.Random(1)
    e = boot(sram=[rnd.randrange(256) for _ in range(0x2000)])
    assert e.read("wSaveStatus") == FRESH
    assert e.settings() == (0, 5)
    assert block_valid(e.sram(SAVE_A, SB_SIZE))
    assert slots(e.sram(SAVE_A, SB_SIZE)) == {}


def test_nothing_persists_between_emulators(boot):
    e = boot()
    e.write_settings(3, 7)
    e2 = boot()
    assert e2.read("wSaveStatus") == FRESH and e2.settings() == (0, 5)


def test_good_save_is_kept_at_boot(boot):
    e = boot()
    e.write_settings(-7, 8)
    e2 = boot(sram=e.dump())
    assert e2.read("wSaveStatus") == OK
    assert e2.settings() == (-7, 8)


# --- settings -----------------------------------------------------------------------

@pytest.mark.parametrize("offset, speed", [(-20, 1), (20, 9), (-1, 5), (13, 2)])
def test_settings_round_trip(boot, offset, speed):
    e = boot()
    e.write_settings(offset, speed)
    assert not e.sram_enabled()
    assert e.sram(SAVE_A + 5, 2) == [offset & 0xFF, speed]
    assert block_valid(e.sram(SAVE_A, SB_SIZE))
    assert e.sram(SAVE_B, SB_SIZE) == e.sram(SAVE_A, SB_SIZE)
    e2 = boot(sram=e.dump())
    assert e2.settings() == (offset, speed)


@pytest.mark.parametrize("offset, speed, stored", [
    (21, 5, (0, 5)), (-21, 3, (0, 3)), (4, 0, (4, 5)), (4, 10, (4, 5))])
def test_out_of_range_settings_become_defaults(boot, offset, speed, stored):
    e = boot()
    e.write_settings(offset, speed)
    assert e.settings() == stored
    assert boot(sram=e.dump()).settings() == stored


# --- records ------------------------------------------------------------------------

def test_never_played_record(boot):
    e = boot()
    for i in range(e.song_count()):
        assert e.read_record(i) == {"score": 0, "rank": 0xFF, "flags": 0, "plays": 0}
        assert not e.sram_enabled()


def test_result_stored_for_the_right_song(boot):
    e = boot()
    i, j = e.song_index("TestPlay"), e.song_index("TestPlayEnd")
    commits = e.read("wSaveCommits")
    e.write_result(i, 1234567, 1, CLEARED)
    assert not e.sram_enabled()
    assert e.read("wSaveCommits") == commits + 1
    assert e.read_record(i) == {"score": 1234567, "rank": 1, "flags": CLEARED, "plays": 1}
    assert e.read_record(j)["rank"] == 0xFF
    a = e.sram(SAVE_A, SB_SIZE)
    assert block_valid(a) and e.sram(SAVE_B, SB_SIZE) == a
    assert list(slots(a)) == [song_id(e.header(i))]
    # and after a power cycle
    e2 = boot(sram=e.dump())
    assert e2.read_record(i)["score"] == 1234567


def test_best_of_merge(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 5000, 2, CLEARED)
    e.write_result(i, 3000, 1, FULL_COMBO)          # lower score, better rank
    assert e.read_record(i) == {"score": 5000, "rank": 1, "flags": 3, "plays": 2}
    e.write_result(i, 9999, 4, 0)                   # better score, worse rank
    assert e.read_record(i) == {"score": 9999, "rank": 1, "flags": 3, "plays": 3}
    e.write_result(i, 10000, 3, 0)                  # BCD: 00 01 00 00 > 00 00 99 99
    assert e.read_record(i)["score"] == 10000
    e.write_result(i, 9000, 0, 0)                   # rank S
    r = e.read_record(i)
    assert (r["score"], r["rank"], r["plays"]) == (10000, 0, 5)
    e.write_result(i, 99999999, 2, 0)
    assert e.read_record(i)["score"] == 99999999


def test_unplayed_result_rank_ff_merges(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 0, 0xFF, 0)                   # e.g. quit with no rank
    assert e.read_record(i) == {"score": 0, "rank": 0xFF, "flags": 0, "plays": 1}
    e.write_result(i, 10, 4, CLEARED)
    assert e.read_record(i) == {"score": 10, "rank": 4, "flags": CLEARED, "plays": 2}


def test_plays_saturate(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 100, 3, 0)
    a = e.sram(SAVE_A, SB_SIZE)
    n = next(k for k in range(SLOTS) if a[SB_SLOTS + k * SLOT_SIZE] | a[SB_SLOTS + k * SLOT_SIZE + 1])
    e.poke_sram(SAVE_A + SB_SLOTS + n * SLOT_SIZE + 8, [0xFE, 0xFF])
    e.write_result(i, 100, 3, 0)
    assert e.read_record(i)["plays"] == 0xFFFF
    e.write_result(i, 100, 3, 0)
    assert e.read_record(i)["plays"] == 0xFFFF


def test_records_follow_the_song_when_its_index_changes(boot, tmp_path):
    e = boot()
    i, j = e.song_index("TestPlay"), e.song_index("TestPlayEnd")
    e.write_result(i, 4242, 0, CLEARED | FULL_COMBO)
    e.write_result(j, 777, 3, CLEARED)
    sram = e.dump()
    # the same ROM with the two SongList entries swapped (SongList is in ROM0)
    rom = bytearray(ROM.read_bytes())
    base = e.addr("SongList") + 1
    ei, ej = base + 3 * i, base + 3 * j
    rom[ei:ei + 3], rom[ej:ej + 3] = rom[ej:ej + 3], rom[ei:ei + 3]
    swapped = tmp_path / "swapped.gbc"
    swapped.write_bytes(bytes(rom))
    e2 = boot(rom=swapped, sram=sram)
    assert e2.read("wSaveStatus") == OK
    assert e2.header(j) == e.header(i)
    assert e2.read_record(j) == {"score": 4242, "rank": 0, "flags": 3, "plays": 1}
    assert e2.read_record(i) == {"score": 777, "rank": 3, "flags": CLEARED, "plays": 1}
    e2.write_result(j, 5000, 1, 0)                  # TestPlay again, new index
    assert e2.read_record(j)["score"] == 5000
    assert len(slots(e2.sram(SAVE_A, SB_SIZE))) == 2


def test_full_table_reuses_the_least_recently_played_slot(boot):
    e = boot()
    dump = e.dump()
    # 64 fake songs, stamps 1..64 with the clock at 64; slot 37 is the oldest
    stamps = list(range(2, 66))
    stamps[37] = 1
    for k in range(SLOTS):
        o = SB_SLOTS + k * SLOT_SIZE
        dump[o:o + SLOT_SIZE] = [k + 0x10, 0xEE] + bcd_bytes(k) + [2, 1, 1, 0] + [stamps[k], 0]
    dump[8:10] = [65, 0]
    e2 = boot(sram=fix_checksum(dump))
    assert e2.read("wSaveStatus") == OK
    i = e2.song_index("TestPlay")
    e2.write_result(i, 31337, 1, CLEARED)
    a = e2.sram(SAVE_A, SB_SIZE)
    s = slots(a)
    assert len(s) == SLOTS
    assert (37 + 0x10) | 0xEE00 not in s            # the oldest one went
    assert a[SB_SLOTS + 37 * SLOT_SIZE:SB_SLOTS + 37 * SLOT_SIZE + 2] == \
        [song_id(e2.header(i)) & 0xFF, song_id(e2.header(i)) >> 8]
    assert e2.read_record(i) == {"score": 31337, "rank": 1, "flags": CLEARED, "plays": 1}
    assert a[8:10] == [66, 0] and s[song_id(e2.header(i))][1] == 66
    # the next new song replaces the next oldest (stamp 2: slot 0)
    j = e2.song_index("TestPlayEnd")
    e2.write_result(j, 1, 4, 0)
    assert (0 + 0x10) | 0xEE00 not in slots(e2.sram(SAVE_A, SB_SIZE))


# --- robustness ---------------------------------------------------------------------

def test_bad_checksum_in_a_restores_from_b(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 800, 2, CLEARED)
    e.write_settings(5, 6)
    dump = e.dump()
    dump[SB_DATA_SIZE] ^= 0x01
    e2 = boot(sram=dump)
    assert e2.read("wSaveStatus") == RESTORED
    assert e2.settings() == (5, 6)
    assert e2.read_record(i)["score"] == 800
    assert e2.sram(SAVE_A, SB_SIZE) == e2.sram(SAVE_B, SB_SIZE)
    assert block_valid(e2.sram(SAVE_A, SB_SIZE))


def test_bad_checksum_in_both_copies_resets(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 800, 2, CLEARED)
    e.write_settings(5, 6)
    dump = e.dump()
    dump[SB_DATA_SIZE] ^= 0x01
    dump[0x400 + SB_DATA_SIZE] ^= 0x01
    e2 = boot(sram=dump)
    assert e2.read("wSaveStatus") == FRESH
    assert e2.settings() == (0, 5)
    assert e2.read_record(i)["rank"] == 0xFF


def test_power_cut_during_a_write_loses_only_that_write(boot):
    e = boot()
    i = e.song_index("TestPlay")
    e.write_result(i, 800, 2, CLEARED)
    before = e.dump()
    e.write_result(i, 900, 1, FULL_COMBO)
    after = e.dump()
    # cut while A was being changed: A has the new data, no new checksum, B old
    cut = after[:SB_DATA_SIZE] + before[SB_DATA_SIZE:]
    e2 = boot(sram=cut)
    assert e2.read("wSaveStatus") == RESTORED
    assert e2.read_record(i) == {"score": 800, "rank": 2, "flags": CLEARED, "plays": 1}
    # cut while A was being copied to B: A is complete
    cut = after[:0x400] + before[0x400:0x400 + 100] + after[0x400 + 100:]
    e3 = boot(sram=cut)
    assert e3.read("wSaveStatus") == OK
    assert e3.read_record(i)["score"] == 900
    assert e3.sram(SAVE_B, SB_SIZE) == e3.sram(SAVE_A, SB_SIZE)


def test_other_version_resets(boot):
    e = boot()
    e.write_settings(9, 9)
    dump = e.dump()
    dump[4] = 2                                     # valid checksums, version 2
    e2 = boot(sram=fix_checksum(dump))
    assert e2.read("wSaveStatus") == FRESH and e2.settings() == (0, 5)


def test_sram_disabled_after_every_call(boot):
    e = boot()
    e.pb.memory[0x0000] = 0x0A                      # the check itself works
    assert e.sram_enabled()
    e.pb.memory[0x0000] = 0x00
    assert not e.sram_enabled()                     # after SaveInit
    i = e.song_index("TestPlay")
    for name, a in (("SaveReadRecord", i), ("SaveWriteSettings", 0),
                    ("SaveWriteResult", i), ("SaveReadRecord", i), ("SaveInit", 0)):
        e.call(name, a)
        assert not e.sram_enabled(), name


def test_rom_bank_restored(boot):
    e = boot()
    bank = e.read("hCurROMBank")
    i = e.song_index("TestPlay")
    e.call("SaveReadRecord", i)
    e.call("SaveWriteResult", i)
    assert e.read("hCurROMBank") == bank
