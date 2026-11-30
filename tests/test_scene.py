"""Scene: the animation box (default scene + scene scripts).

Songs: songs/test_scene.asm (a script using every command),
songs/test_scene_default.asm (no script, 150 BPM, music + a few notes),
songs/test_scene_fs.asm (the FirstSteps scene, songs/scenes/first_steps.asm),
songs/test_scene_spin.asm (a script loop without a wait).

PyBoy's frame boundary is not tied to VBlank once the LCD has been switched
off and on, so a tick can end in the middle of SceneUpdate. The tests take a
snapshot of the scene's state with a hook right after the main loop's
`call SceneUpdate`, keyed by `wSceneFrame` (the song frame SceneUpdate ran
for): `sc.at(f)` is the state after the update for frame f, i.e. what the
next VBlank shows.
"""
import pathlib
import re

from conftest import BOOT_FRAMES, Emu, ROM

ROOT = pathlib.Path(__file__).resolve().parents[1]
FPS = 59.7275


def gfx_consts():
    text = (ROOT / "src" / "scene" / "scene_gfx.inc").read_text()
    return {m[1]: int(m[2].replace("$", "0x"), 0)
            for m in re.finditer(r"DEF (\w+) EQU (\$?[0-9A-Fa-f]+)", text)}


C = gfx_consts()
# OAM slots (src/scene/scene.asm)
SLOT_BUBBLE, SLOT_MASCOT, SLOT_EQ_LOW, SLOT_EQ_HIGH, SLOT_STARS = 0, 2, 6, 14, 22
SLOT_END = SLOT_STARS + C["NUM_STARS"]
MASCOT_REST_Y = C["MASCOT_Y"] + 16     # OAM y of the mascot's top row on the ground
EMOTE_EXCLAIM, EMOTE_NOTE, EMOTE_HEART = 0, 1, 2
STATE_PLAY = 1


def beat_frame(beat, bpm):
    """Same rounding as scene_wait_beat."""
    return (beat * 358365 + bpm * 50) // (bpm * 100)


class Snap(dict):
    def oam(self, slot):
        return self["oam"][slot * 4:slot * 4 + 4]

    def mascot_y(self):
        return self.oam(SLOT_MASCOT)[0]

    def bubble(self):
        """(left tile, right tile) of the bubble, or None if hidden."""
        left, right = self.oam(SLOT_BUBBLE), self.oam(SLOT_BUBBLE + 1)
        if left[0] == 0:
            assert right[0] == 0
            return None
        return left[2], right[2]


class Scene:
    """Starts a song and records the scene's state after every SceneUpdate."""
    VARS = {"wSceneOn": 1, "wSceneEmote": 1, "wSceneArms": 1, "wSceneEq": 8,
            "wSceneWin": C["NUM_BODY_CELLS"], "wScenePal": 8, "wSceneBase": 2,
            "wScenePtr": 2, "wScenePhase": 4, "wCombo": 1, "wAudioTrigCount": 4}

    def __init__(self, emu, song):
        self.emu = emu
        self.snaps = {}
        m = emu.pb.memory
        self.addrs = {k: emu.addr(k) for k in self.VARS}
        self.oam_addr, self.frame_addr = emu.addr("wShadowOAM"), emu.addr("wSceneFrame")
        self.state_addr = emu.addr("hGameState")
        self.starts_addr = emu.addr("wSongStarts")
        # nothing is pressed here: keep the 1 s auto-pause from stopping the song
        self.idle_addrs = (emu.addr("wIdle"), emu.addr("wIdleMiss"))
        self.starts = (m[self.starts_addr] + 1) & 0xFF      # only record this song
        self.mem = m
        emu.pb.hook_register(0, self.after_scene_update(emu), self._hook, None)
        emu.start_song(song, settle=0)

    @staticmethod
    def after_scene_update(emu):
        """Address right after the main loop's `call SceneUpdate`."""
        target = emu.addr("SceneUpdate")
        call = bytes([0xCD, target & 0xFF, target >> 8])
        start = emu.addr("MainLoop.play")
        code = bytes(emu.pb.memory[start + i] for i in range(32))
        return start + code.index(call) + 3

    def _hook(self, _):
        m = self.mem
        if m[self.state_addr] != STATE_PLAY or m[self.starts_addr] != self.starts:
            return
        for a in self.idle_addrs:
            m[a] = 0
        f = m[self.frame_addr] | m[self.frame_addr + 1] << 8
        if f == 0xFFFF or f in self.snaps:
            return
        s = Snap(oam=[m[self.oam_addr + i] for i in range(32 * 4)])
        for k, n in self.VARS.items():
            v = [m[self.addrs[k] + i] for i in range(n)]
            s[k] = v[0] if n == 1 else v[0] | v[1] << 8 if n == 2 and k != "wScenePal" else v
        self.snaps[f] = s

    def at(self, f):
        for _ in range(f + 300):
            if f in self.snaps:
                return self.snaps[f]
            if self.snaps and max(self.snaps) > f:
                raise AssertionError(f"no scene update for frame {f}")
            self.emu.run(1)
        raise AssertionError(f"frame {f} not reached")

    def read(self, name, n=1):
        return self.emu.read(name, n)


def emote_tiles(emu, emote):
    t = emu.read("SceneEmoteTiles", 3, 3 * emote)
    return t[0], t[1]


def expect_emote(sc, f, emote):
    assert sc.at(f).bubble() == emote_tiles(sc.emu, emote), f"emote {emote} at frame {f}"


# --- default scene ---------------------------------------------------------------

def test_default_scene_without_script(emu):
    sc = Scene(emu, "TestSceneDefault")
    s = sc.at(2)
    assert s["wSceneOn"] == 1
    assert s["wScenePtr"] == 0
    for slot in range(SLOT_MASCOT, SLOT_MASCOT + 4):
        y, x, tile, attr = s.oam(slot)
        assert y and attr & 0x08, "mascot sprites use VRAM bank 1"
    assert s.bubble() is None


def test_mascot_bounces_on_the_beat(emu):
    bpm = 150
    sc = Scene(emu, "TestSceneDefault")
    ys = {f: sc.at(f).mascot_y() for f in range(0, beat_frame(6, bpm) + 1)}
    for b in range(1, 6):
        on = beat_frame(b, bpm)
        mid = round((b - 0.5) * 60 * FPS / bpm)
        assert ys[on] == MASCOT_REST_Y, f"on the ground at beat {b}"
        assert ys[mid] == MASCOT_REST_Y - 5, f"highest half-way to beat {b}"
        beat = [ys[f] for f in range(beat_frame(b - 1, bpm), on)]
        assert min(beat) == MASCOT_REST_Y - 5 and max(beat) == MASCOT_REST_Y
        assert sc.at(on)["wScenePhase"][3] == b
        assert sc.at(on - 1)["wScenePhase"][3] == b - 1


def test_hit_raises_arms_and_equalizer(emu):
    sc = Scene(emu, "TestSceneDefault")
    sc.at(117)                          # A note at 120
    while emu.read16("wSongFrame") < 118:
        emu.run(1)
    emu.press("A", frames=2)
    hit = next(f for f in range(118, 126) if sc.at(f)["wCombo"] == 1)
    s = sc.at(hit)
    assert s["wSceneArms"] > 0
    assert s.oam(SLOT_MASCOT)[2] in (C["T_MASCOT_TOP"] + 2, C["T_MASCOT_TOP"] + 3), "arms up"
    assert s["wSceneEq"][6] >= 64 and s["wSceneEq"][7] >= 64, "the A bars jump"
    assert s.oam(SLOT_EQ_HIGH + 6)[0] != 0, "a bar taller than 8 px uses its upper sprite"
    assert sc.at(hit + 12).oam(SLOT_MASCOT)[2] in (C["T_MASCOT_TOP"], C["T_MASCOT_TOP"] + 1), \
        "arms down again"


def test_equalizer_follows_music(emu):
    sc = Scene(emu, "TestSceneDefault")
    seen = {tuple(sc.at(f)["wSceneEq"][:2]) for f in range(30, 200)}   # pulse 1 -> bars 0, 1
    assert len(seen) > 10


def test_windows_change_every_bar(emu):
    bpm = 150
    sc = Scene(emu, "TestSceneDefault")
    wins = [sc.at(f)["wSceneWin"] for f in range(1, beat_frame(9, bpm))]
    changes = [f + 1 for f in range(1, len(wins)) if wins[f] != wins[f - 1]]
    assert changes == [beat_frame(4, bpm), beat_frame(8, bpm)]
    assert emu.read("wSceneWinDirty") == 0, "uploaded in VBlank"


def test_sprites_stay_in_the_box(emu):
    sc = Scene(emu, "TestSceneFirstSteps")
    left, top = C["SCENE_BOX_X"], C["SCENE_BOX_Y"]
    right, bottom = left + C["SCENE_BOX_W"], top + C["SCENE_BOX_H"]
    for f in range(0, 760, 3):
        if f % 30 == 0:
            emu.press("SELECT", "A", frames=1)
        s = sc.at(f)
        for slot in range(32):
            y, x, tile, attr = s.oam(slot)
            if y == 0:
                continue
            assert slot < SLOT_END
            assert left <= x - 8 < right and top - 8 <= y - 16 < bottom, f"slot {slot} at {x}, {y}"
            if slot < SLOT_STARS:
                assert x - 8 + 8 <= right, f"slot {slot} x {x}"
            assert C["SCENE_FIRST_TILE"] <= tile < C["SCENE_FIRST_TILE"] + C["SCENE_TILE_COUNT"]


# --- scripts --------------------------------------------------------------------

def test_script_waits_and_default(emu):
    sc = Scene(emu, "TestScene")
    s = sc.at(29)
    assert s["wSceneOn"] == 0
    assert all(s.oam(slot)[0] == 0 for slot in range(SLOT_END)), "nothing before scene_default"
    s = sc.at(30)
    assert s["wSceneOn"] == 1
    assert s.mascot_y() != 0


def test_script_emotes(emu):
    sc = Scene(emu, "TestScene")
    expect_emote(sc, 30, EMOTE_NOTE)
    expect_emote(sc, 49, EMOTE_NOTE)
    assert sc.at(50).bubble() is None
    assert sc.at(118).bubble() is None
    expect_emote(sc, beat_frame(4, 120), EMOTE_EXCLAIM)      # 119
    s = sc.at(119)
    assert s.oam(SLOT_BUBBLE)[0] == s.mascot_y() - 8, "over the mascot"
    expect_emote(sc, 128, EMOTE_EXCLAIM)
    assert sc.at(129).bubble() is None


def test_scene_asm_runs(emu):
    sc = Scene(emu, "TestScene")
    sc.at(140)
    assert emu.read("wTestSceneMarker") == 0x5A
    assert emu.read16("wTestSceneAsmFrame") == 119


def test_scene_jump_loops_and_end_stops(emu):
    sc = Scene(emu, "TestScene")
    heart = emote_tiles(emu, EMOTE_HEART)
    hearts = [f for f in range(130, 420) if sc.at(f).bubble() == heart]
    # rebase at frame 200 -> beat 7 (frame 209); one beat later, 3 times round
    starts = [f for f in hearts if f - 1 not in hearts]
    assert starts == [239, 269, 299]
    assert len(hearts) == 30
    assert sc.at(200)["wSceneBase"] == 209
    assert sc.at(299)["wSceneBase"] == 269
    assert emu.read("wTestSceneLoops") == 3
    assert sc.at(299)["wScenePtr"] == 0, "scene_end stops the script"
    for f in range(420, 700, 7):
        assert sc.at(f).bubble() is None, "nothing after scene_end"
    assert sc.at(699).mascot_y() != 0, "the scene keeps animating"


def test_loop_without_wait_does_not_hang(emu):
    sc = Scene(emu, "TestSceneSpin")
    sc.at(10)
    spins = emu.read16("wTestSceneSpins")
    sc.at(70)
    per_frame = (emu.read16("wTestSceneSpins") - spins) / 60
    assert 10 <= per_frame <= 16


def test_first_steps_scene(emu):
    b = lambda n: beat_frame(n, 120)
    sc = Scene(emu, "TestSceneFirstSteps")
    s = sc.at(1)
    assert s["wSceneOn"] == 1
    sky = s["wScenePal"][4:6]
    expect_emote(sc, b(4), EMOTE_NOTE)
    s = sc.at(b(8) - 1)
    assert s.bubble() is None
    assert s.oam(SLOT_MASCOT)[3] & 7 == 0, "yellow mascot"
    expect_emote(sc, b(8), EMOTE_EXCLAIM)
    assert sc.at(b(8)).oam(SLOT_MASCOT)[3] & 7 == 1, "green mascot (wave voice)"
    expect_emote(sc, b(8) + 29, EMOTE_EXCLAIM)
    assert sc.at(b(8) + 30).bubble() is None, "one beat"

    # bar 4: deep sky (scene_asm), on screen too
    sc.at(b(12) - 4)
    before = emu.screen()
    assert sc.at(b(12) - 1)["wScenePal"][4:6] == sky
    assert sc.at(b(12))["wScenePal"][4:6] != sky
    sc.at(b(12) + 3)
    deep = emu.screen()
    y, x = 44, 100                      # solid sky, no sprite there
    assert (before[y, x] != deep[y, x]).any(), "sky color changed"
    expect_emote(sc, b(14), EMOTE_HEART)

    # the loop: phrase 2 starts at beat 16 with the night sky and a yellow mascot
    s = sc.at(b(16))
    assert s["wScenePal"][4:6] == sky
    assert s.oam(SLOT_MASCOT)[3] & 7 == 0
    sc.at(b(16) + 3)
    assert (emu.screen()[y, x] == before[y, x]).all()
    expect_emote(sc, b(20), EMOTE_NOTE)
    assert sc.at(b(24) - 1).bubble() is None
    expect_emote(sc, b(24), EMOTE_EXCLAIM)
    assert sc.at(b(24)).oam(SLOT_MASCOT)[3] & 7 == 1


def test_scene_follows_the_music_after_the_lead_in(emu):
    """The real FirstSteps song has a 2 s lead-in (SONGHDR_LEAD): its script's
    waits and the mascot's beat count from where the music starts."""
    lead = round(2 * FPS)                                   # 119
    b = lambda n: lead + beat_frame(n, 120)
    sc = Scene(emu, "FirstSteps")
    s = sc.at(0)
    assert s["wSceneBase"] == lead
    assert s["wSceneOn"] == 1, "scene_default runs at once"
    # silence during the lead-in; the first bass note (pulse 2) at song frame
    # `lead`, together with beat 0
    notes = {f: sc.at(f)["wAudioTrigCount"] for f in range(0, b(1))}
    first = min(f for f in notes if notes[f] != notes[0])
    assert first == lead
    assert notes[lead][1] == notes[0][1] + 1
    assert sc.at(lead)["wScenePhase"][3] == 0
    # the mascot lands on every beat, during the lead-in too
    for n in range(-3, 5):
        assert sc.at(b(n)).mascot_y() == MASCOT_REST_Y, f"on the ground at beat {n}"
        assert sc.at(b(n) + 15).mascot_y() < MASCOT_REST_Y
    assert sc.at(b(1))["wScenePhase"][3] == 1
    assert sc.at(b(1) - 1)["wScenePhase"][3] == 0
    assert sc.at(lead - 1)["wScenePhase"][3] == 0xFF, "before beat 0: negative beats"
    # script waits: the note bubble at beat 4, "!" and the green mascot at beat 8
    assert sc.at(b(4) - 1).bubble() is None
    expect_emote(sc, b(4), EMOTE_NOTE)
    assert sc.at(b(8) - 1).oam(SLOT_MASCOT)[3] & 7 == 0
    expect_emote(sc, b(8), EMOTE_EXCLAIM)
    assert sc.at(b(8)).oam(SLOT_MASCOT)[3] & 7 == 1
    # the loop rebases on the beat: phrase 2 at beat 16
    assert sc.at(b(16) + 1)["wSceneBase"] == b(16)
    expect_emote(sc, b(20), EMOTE_NOTE)


def test_a_fractional_bpm_does_not_drift(emu):
    """songs/test_tempo.asm: 27.4 frames a beat, the header's BPM is rounded.
    The beat and scene_wait_beat go by the exact tempo (song_tempo)."""
    b = lambda n: 100 + round(n * 27.4)
    sc = Scene(emu, "TestTempo")
    for n in (1, 20, 100, 149, 180):
        assert sc.at(b(n) - 1)["wScenePhase"][3] == n - 1
        assert sc.at(b(n))["wScenePhase"][3] == n
        assert sc.at(b(n)).mascot_y() == MASCOT_REST_Y
        if n == 149:
            assert sc.at(b(150) - 1).bubble() is None
            expect_emote(sc, b(150), EMOTE_HEART)


# --- screen -----------------------------------------------------------------------

def sprites_on_rom(tmp_path):
    """The ROM with OBJ display forced on in the playfield's LCDC values
    (ld a, %11110001 / %11111001; ldh [rLCDC], a), until the playfield sets
    LCDCF_OBJON itself. Does nothing once it does."""
    rom = bytearray(ROM.read_bytes())
    for pat in (b"\x3e\xf1\xe0\x40", b"\x3e\xf9\xe0\x40"):
        i = rom.find(pat)
        while i >= 0:
            rom[i + 1] |= 0x02
            i = rom.find(pat, i + 1)
    out = tmp_path / "objon.gbc"
    out.write_bytes(rom)
    return out


def test_box_is_drawn(emu):
    sc = Scene(emu, "TestSceneDefault")
    sc.at(10)
    s = emu.screen()
    box = s[16:72, 88:160, :3].reshape(-1, 3)
    colors = {tuple(int(v) for v in c) for c in box}
    assert len(colors) >= 4, "frame, sky, skyline, moon/windows"
    # the panel's left border runs through the box in the same color
    assert (s[16:72, 88] == s[8, 88]).all()
    assert (s[16:72, 88] == s[100, 88]).all()


def test_screenshot(rom, tmp_path):
    """FirstSteps scene at beat 8 ("!" + green mascot) with sprites on: saves
    build/scene.png."""
    emu = Emu(sprites_on_rom(tmp_path))
    try:
        emu.run(BOOT_FRAMES)
        sc = Scene(emu, "TestSceneFirstSteps")
        for f in (60, 150, 236):
            sc.at(f)
            emu.press("B", "START", frames=1)
        sc.at(beat_frame(8, 120) + 6)
        out = ROOT / "build" / "scene.png"
        emu.screenshot(out)
        box = emu.screen()[16:72, 88:160, :3].astype(int)
        white = ((box[..., 0] > 230) & (box[..., 1] > 230) & (box[..., 2] > 230)).sum()
        green = ((box[..., 1] > 200) & (box[..., 0] < 200) & (box[..., 2] < 170)).sum()
        assert white > 20, "the bubble"
        assert green > 30, "the green mascot"
    finally:
        emu.stop()
