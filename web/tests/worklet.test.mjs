// The emulator worklet (web/emulator-worklet.js), run in Node with the real
// emulator and ROM of build/web. `make test-web` builds that first.
import assert from "node:assert/strict";
import fs from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const ROOT = new URL("../../", import.meta.url);
const read = (path) => fs.readFileSync(new URL(path, ROOT));
const copy = (b) => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);

const CODE = read("build/web/emulator-worklet.js").toString();
const WASM = copy(read("build/web/binjgb.wasm"));
const ROM = copy(read("build/web/twinote_rhythm.gbc"));
const SYMS = Object.fromEntries(
  read("build/twinote_rhythm.sym").toString().split("\n")
    .filter((l) => l && !l.startsWith(";"))
    .map((l) => l.split(" ")).map(([at, name]) => [name, parseInt(at.split(":")[1], 16)]));

const TICKS_PER_SECOND = 4194304;
const FRAME_TICKS = 70224;
const UNWRITTEN = 255;
const [STATE_MENU, , , STATE_TITLE, STATE_OPTIONS] = [0, 1, 2, 3, 4];

async function player({ rate = 48000, save = null, rom = ROM } = {}) {
  const posted = [];
  let Processor;
  let saved = null;
  let failed = null;
  const scope = {
    WebAssembly, console, sampleRate: rate, currentTime: 0,
    AudioWorkletProcessor: class {
      constructor() {
        this.port = {
          postMessage: (m) => {
            posted.push(m.type);
            if (m.type === "frame") this.receive({ type: "frame-done", pixels: m.pixels });
            if (m.type === "save") saved = m.data;
            if (m.type === "error") failed = m.message;
          },
        };
      }
    },
    registerProcessor: (_, c) => { Processor = c; },
  };
  vm.createContext(scope);
  vm.runInContext(CODE, scope);
  const p = new Processor({ processorOptions: { wasm: WASM, rom, save } });
  for (let i = 0; i < 400 && !p.ready && !failed; i++) await new Promise((r) => setTimeout(r, 5));
  const self = {
    p, posted,
    get save() { return saved; },
    get error() { return failed; },
    mem: (name) => p.m._emulator_read_mem(p.e, SYMS[name]),
    poke: (name, value) => p.m._emulator_write_mem(p.e, SYMS[name], value),
    key: (key, down) => p.receive({ type: "key", key, down }),
    // Runs for a time; returns the left channel.
    run(seconds) {
      const left = [];
      for (let n = Math.round(seconds * rate / 128); n > 0; n--) {
        const out = [new Float32Array(128), new Float32Array(128)];
        p.process([], [out]);
        scope.currentTime += 128 / rate;
        left.push(...out[0]);
      }
      return left;
    },
    tap(key, seconds = 0) {
      self.key(key, true);
      if (seconds) self.run(seconds);
      self.key(key, false);
      self.run(1.5);
    },
  };
  return self;
}

// Starts a song through the game's debug hook at an exact tick, however the
// emulator is being run.
function startSongAt(m, ticks, index) {
  const run = m._emulator_run_until_f64;
  let done = false;
  m._emulator_run_until_f64 = (e, until) => {
    if (done) return run(e, until);
    const event = run(e, Math.min(until, ticks));
    if (m._emulator_get_ticks_f64(e) >= ticks) {
      m._emulator_write_mem(e, SYMS.wDebugStartSong, index + 1);
      done = true;
    }
    return event;
  };
}

for (const rate of [44100, 48000]) {
  test(`no sample is lost or repeated at ${rate} Hz`, async () => {
    const SECONDS = 14;
    const at = 4 * TICKS_PER_SECOND;

    const a = await player({ rate });
    startSongAt(a.p.m, at, 2);
    const got = [];
    const set = a.p.fifo.set.bind(a.p.fifo);
    a.p.fifo.set = (bytes, to) => { got.push(...bytes); set(bytes, to); };
    a.run(SECONDS);

    // the same, in one block as long as the whole run
    const b = await player({ rate });
    const { m } = b.p;
    m._emulator_delete(b.p.e);
    const rom = m._malloc(ROM.byteLength);
    m.HEAPU8.set(new Uint8Array(ROM), rom);
    const e = m._emulator_new_simple(rom, ROM.byteLength, rate, rate * SECONDS, 0);
    m._emulator_set_default_joypad_callback(e, m._joypad_new());
    startSongAt(m, at, 2);
    const ptr = m._get_audio_buffer_ptr(e);
    const whole = m.HEAPU8.subarray(ptr, ptr + m._get_audio_buffer_capacity(e)).fill(UNWRITTEN);
    while (!(m._emulator_run_until_f64(e, m._emulator_get_ticks_f64(e) + FRAME_TICKS) & 2));

    const n = Math.min(got.length, whole.indexOf(UNWRITTEN));
    assert.ok(n > 2 * rate * (SECONDS - 1), "compared nearly all of it");
    assert.ok(whole.subarray(0, n).filter((x) => x).length > 10000, "there is music in it");
    let first = -1;
    for (let i = 0; i < n && first < 0; i++) if (got[i] !== whole[i]) first = i;
    assert.equal(first, -1, "first different byte");
  });
}

test("a tap shorter than a frame is seen, wherever it falls in the frame", async () => {
  for (let i = 0; i < 12; i++) {
    const a = await player();
    a.run(4 + i * 0.0015);
    assert.equal(a.mem("hGameState"), STATE_TITLE);
    a.tap("start");                      // down and up at once
    assert.equal(a.mem("hGameState"), STATE_MENU, `tap ${i}`);
  }
});

test("two taps at once of one key are two presses", async () => {
  const a = await player();
  a.run(4);
  a.tap("down");
  a.tap("A");
  assert.equal(a.mem("hGameState"), STATE_OPTIONS);
  const before = a.mem("wSettingOffset");
  for (let i = 0; i < 2; i++) { a.key("right", true); a.key("right", false); }
  a.run(1);
  assert.equal(a.mem("wSettingOffset"), before + 2);
});

test("opposite directions are never down together", async () => {
  const a = await player();
  a.run(4);
  const down = {};
  for (const key of ["up", "down", "left", "right"]) {
    const set = a.p.m["_set_joyp_" + key];
    a.p.m["_set_joyp_" + key] = (e, v) => {
      down[key] = v;
      assert.ok(!(down.up && down.down) && !(down.left && down.right), JSON.stringify(down));
      set(e, v);
    };
  }
  // rolls faster than a frame, both ways
  for (const [one, two] of [["up", "down"], ["down", "up"], ["left", "right"], ["right", "left"]]) {
    a.key(one, true); a.run(0.004);
    a.key(one, false); a.key(two, true); a.run(0.004);
    assert.ok(!down[two], "the second waits");
    a.run(0.05);
    assert.ok(down[two], "and then it is pressed");
    a.key(two, false); a.run(0.1);
  }
});

test("a key sounds within about a frame", async () => {
  const delays = [];
  for (let i = 0; i < 16; i++) {
    const a = await player();
    a.run(3);
    a.poke("wDebugStartSong", 3);
    a.run(1 + i * 0.0011);               // in the song's silent lead-in
    a.key("select", true);
    const at = a.run(0.2).findIndex((x) => Math.abs(x) > 0.004);
    assert.ok(at >= 0, `press ${i} made a sound`);
    delays.push(at / 48);
  }
  assert.ok(Math.max(...delays) < 22, `delays in ms: ${delays.map((d) => d.toFixed(1))}`);
});

test("the save is posted, and a setting comes back from it", async () => {
  const a = await player();
  a.run(3);
  assert.equal(a.save?.byteLength, 8192);
  assert.equal(Buffer.from(a.save).subarray(0, 4).toString(), "RSAV");
  const before = a.mem("wSettingOffset");
  a.tap("down");
  a.tap("A");
  a.tap("right");
  a.tap("B");
  const changed = a.mem("wSettingOffset");
  assert.notEqual(changed, before);

  const b = await player({ save: a.save.slice(0) });
  b.run(3);
  assert.equal(b.mem("wSettingOffset"), changed);
});

test("a save of the wrong size is ignored", async () => {
  const a = await player({ save: new ArrayBuffer(100) });
  a.run(3);
  assert.equal(a.error, null);
  assert.equal(a.mem("hGameState"), STATE_TITLE);
});

test("frames are posted while the page keeps up, and skipped when it doesn't", async () => {
  const a = await player();
  a.run(3);
  const n = a.posted.filter((t) => t === "frame").length;
  assert.ok(n > 100 && n <= 3 * 60, `${n} frames in 3 s`);
  a.p.frames.length = 0;                 // the page holds every buffer
  a.run(0.5);
  assert.equal(a.posted.filter((t) => t === "frame").length, n);
});

test("a file that isn't a ROM is reported", async () => {
  const a = await player({ rom: new ArrayBuffer(2000) });
  assert.match(a.error ?? "", /ROM/);
});
