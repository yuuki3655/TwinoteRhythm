"""Test helpers for songc: import path, assembling songs, decoding song banks."""
import pathlib
import shutil
import subprocess
import sys

import pytest

TOOLS = pathlib.Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))


def assemble(asm_path: pathlib.Path, out_dir: pathlib.Path) -> tuple[bytes, dict[str, int]]:
    """rgbasm + rgblink one song file. Returns (rom bytes, label -> ROM offset)."""
    if shutil.which("rgbasm") is None:
        pytest.skip("rgbasm not installed")
    obj = out_dir / "song.o"
    rom = out_dir / "song.gb"
    sym = out_dir / "song.sym"
    # Engine routines a scene script may jump to (scene_resume).
    stub = out_dir / "engine_stub.asm"
    # Engine symbols a scene script may use (src/scene/scene.inc), stubbed so a
    # song links on its own.
    stub.write_text('SECTION "Engine stub", ROM0\n'
                    'SceneResume::\nSceneSetBGColor::\nSceneBaseAtBeat::\n    ret\n'
                    'SECTION "Engine stub WRAM", WRAM0\nwSceneMascotPal:: db\n')
    for src, o in ((asm_path, obj), (stub, out_dir / "engine_stub.o")):
        subprocess.run(["rgbasm", "-Wall", "-I", str(ROOT / "src/include"), "-I", str(ROOT),
                        "-o", str(o), str(src)], check=True, cwd=ROOT)
    subprocess.run(["rgblink", "-o", str(rom), "-n", str(sym), str(obj),
                    str(out_dir / "engine_stub.o")], check=True, cwd=ROOT)
    labels = {}
    for line in sym.read_text().splitlines():
        if not line or line.startswith(";"):
            continue
        loc, name = line.split()[:2]
        bank, addr = (int(x, 16) for x in loc.split(":"))
        labels[name] = bank * 0x4000 + addr - (0x4000 if bank else 0)
    return rom.read_bytes(), labels


class Bank:
    """Reads a song bank out of a linked ROM, like the GB would."""

    def __init__(self, rom: bytes, header: int):
        self.rom = rom
        self.base = header - 0x4000   # ROM offset of bank address $4000

    def byte(self, addr):
        return self.rom[self.base + addr]

    def word(self, addr):
        return self.byte(addr) | self.byte(addr + 1) << 8

    def header(self):
        h = 0x4000
        # chart table (SONGHDR_CHARTS): EASY, NORMAL, HARD; (level, chart) each
        charts = {d: (self.byte(h + 36 + 3 * i), self.word(h + 37 + 3 * i))
                  for i, d in enumerate(("easy", "normal", "hard"))}
        # auto note lists (SONGHDR_AUTOS): EASY, NORMAL, HARD
        autos = {d: self.word(h + 45 + 2 * i) for i, d in enumerate(("easy", "normal", "hard"))}
        return {
            "magic": bytes(self.byte(h + i) for i in range(4)),
            "version": self.byte(h + 4),
            "title": bytes(self.byte(h + 5 + i) for i in range(16)).rstrip(b"\0").decode(),
            "bpm": self.word(h + 21), "audio": self.word(h + 23), "meters": self.word(h + 25),
            "sounds": self.word(h + 27), "scene": self.word(h + 29), "length": self.word(h + 31),
            "lead": self.byte(h + 33), "scene_def": self.word(h + 34),
            "charts": charts, "chart": charts["normal"][1], "level": charts["normal"][0],
            "autos": autos,
        }

    def channel(self, addr, max_steps=100_000):
        """Run one channel's bytecode: list of (frame, op tuple) in play order.

        loop_begin n plays the body n times; call_pat/ret_pat one level.
        Every command read (control commands too) is logged in self.reads.
        """
        out, frame, pc = [], 0, addr
        self.reads = []
        loop_pc = loop_left = ret = None
        for _ in range(max_steps):
            op = self.byte(pc)
            self.reads.append(("note",) if op <= 0x47 else (f"${op:02X}",))
            if op <= 0x47:
                out.append((frame, ("note", op, self.byte(pc + 1))))
                frame += self.byte(pc + 1)
                pc += 2
            elif op in (0x80, 0x81):
                n = self.byte(pc + 1)
                out.append((frame, ("rest" if op == 0x80 else "tie", n)))
                frame += n
                pc += 2
            elif op == 0x82:
                out.append((frame, ("duty_env", self.byte(pc + 1), self.byte(pc + 2))))
                pc += 3
            elif op == 0x83:
                ptr = self.word(pc + 1)
                pattern = tuple(self.byte(ptr + i) for i in range(16))
                out.append((frame, ("wave_inst", pattern, self.byte(pc + 3))))
                pc += 4
            elif op == 0x84:
                n = self.byte(pc + 2)
                out.append((frame, ("noise_hit", self.byte(pc + 1), n)))
                frame += n
                pc += 3
            elif op in (0x85, 0x86, 0x8C):
                name = {0x85: "envelope", 0x86: "pan", 0x8C: "sweep"}[op]
                out.append((frame, (name, self.byte(pc + 1))))
                pc += 2
            elif op == 0x87:
                assert loop_pc is None, "nested loop"
                loop_left = self.byte(pc + 1)
                assert 1 <= loop_left <= 255
                pc += 2
                loop_pc = pc
            elif op == 0x88:
                loop_left -= 1
                if loop_left:
                    pc = loop_pc
                else:
                    pc += 1
                    loop_pc = None
            elif op == 0x8A:
                assert ret is None, "nested call"
                ret = pc + 3
                pc = self.word(pc + 1)
            elif op == 0x8B:
                pc, ret = ret, None
            elif op == 0x89:
                pc = self.word(pc + 1)
            elif op == 0xFF:
                return out, frame
            else:
                raise AssertionError(f"bad opcode ${op:02X} at ${pc:04X}")
        raise AssertionError("channel did not end")

    def sounds(self, addr, count):
        return [tuple(self.byte(addr + 8 * i + k) for k in range(6)) + (self.word(addr + 8 * i + 6),)
                for i in range(count)]

    def chart(self, addr):
        out, pc = [], addr
        while True:
            frame, kind = self.word(pc), self.byte(pc + 2)
            if kind == 0x01:
                out.append(("note", frame, self.byte(pc + 3), self.byte(pc + 4)))
                pc += 5
            elif kind == 0x02:
                out.append(("hold", frame, self.byte(pc + 3), self.word(pc + 4), self.byte(pc + 6)))
                pc += 7
            elif kind == 0x03:
                out.append(("keysound", frame, self.byte(pc + 3), self.byte(pc + 4)))
                pc += 5
            elif kind == 0x04:
                out.append(("auto", frame, self.byte(pc + 3)))
                pc += 4
            elif kind == 0xFF:
                out.append(("end", frame))
                return out
            else:
                raise AssertionError(f"bad chart event {kind} at ${pc:04X}")
