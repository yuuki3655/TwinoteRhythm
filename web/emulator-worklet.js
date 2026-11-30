// The emulator, running in the browser's audio thread.
//
// `make web` puts vendor/binjgb/binjgb.js in front of this file, which defines
// Binjgb(). Emulating where the sound is played keeps the delay between a key
// and its sound as short as the browser allows: no buffer of finished sound
// waits to be played, and the audio clock sets the game's speed.
//
// Messages to the page:   {type: "ready"}, {type: "error", message},
//                         {type: "frame", pixels}, {type: "save", data}
// Messages from the page: {type: "key", key, down}, {type: "frame-done", pixels}

const FRAME_TICKS = 70224;             // one screen frame, in emulator ticks
const EVENT_NEW_FRAME = 1;
const EVENT_AUDIO_BUFFER_FULL = 2;
const BLOCK = 64;                      // sound emulated at a time (samples)
const UNWRITTEN = 255;                 // the emulator's samples end at 240
const KEYS = ["up", "down", "left", "right", "B", "A", "start", "select"];

// The game reads the keys once per frame. A key stays in each state at least
// this long, so it can't miss a tap shorter than a frame.
const MIN_KEY_TICKS = FRAME_TICKS * 1.05;
// A real D-pad can't have these down together: the press waits for the release.
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };

class EmulatorProcessor extends AudioWorkletProcessor {
  constructor({ processorOptions }) {
    super();
    this.ready = false;
    this.keys = new Map(KEYS.map((k) => [k, { queue: [], down: false, changed: -Infinity }]));
    this.frames = [];                  // frame buffers the page isn't using
    this.port.onmessage = ({ data }) => this.receive(data);
    this.boot(processorOptions).catch((e) => this.fail(e));
  }

  fail(error) {
    this.ready = false;
    this.port.postMessage({ type: "error", message: String(error) });
  }

  async boot({ wasm, rom, save }) {
    const m = await Binjgb({
      instantiateWasm: (imports, done) => {
        WebAssembly.instantiate(wasm, imports)
          .then((r) => done(r.instance))
          .catch((e) => this.fail(e));
      },
      print: () => {},
    });
    const romPtr = m._malloc(rom.byteLength);
    m.HEAPU8.set(new Uint8Array(rom), romPtr);
    const e = m._emulator_new_simple(romPtr, rom.byteLength, sampleRate, BLOCK, 0);
    if (!e) throw new Error("the emulator can't open the ROM");
    m._emulator_set_default_joypad_callback(e, m._joypad_new());
    this.m = m;
    this.e = e;
    if (save) this.loadSave(new Uint8Array(save));

    this.screen = m.HEAPU8.subarray(m._get_frame_buffer_ptr(e))
      .subarray(0, m._get_frame_buffer_size(e));
    for (let i = 0; i < 3; i++) this.frames.push(new Uint8Array(this.screen.length));

    const soundPtr = m._get_audio_buffer_ptr(e);
    this.sound = m.HEAPU8.subarray(soundPtr, soundPtr + m._get_audio_buffer_capacity(e));
    this.sound.fill(UNWRITTEN);
    this.fifo = new Uint8Array(8192);  // left, right, left, right...
    this.fifoStart = this.fifoEnd = 0;

    // The Game Boy's output capacitor: takes the constant part off the sound.
    this.charge = Math.pow(0.998943, 4194304 / sampleRate);
    this.cap = [0, 0];

    this.saveAt = 0;
    this.ready = true;
    this.port.postMessage({ type: "ready" });
  }

  receive(data) {
    if (data.type === "key") {
      this.keys.get(data.key).queue.push(data.down);
    } else if (data.type === "frame-done") {
      this.frames.push(new Uint8Array(data.pixels));
    }
  }

  // --- save -----------------------------------------------------------------
  withSaveData(use) {
    const { m, e } = this;
    const file = m._ext_ram_file_data_new(e);
    const ptr = m._get_file_data_ptr(file);
    const result = use(file, m.HEAPU8.subarray(ptr, ptr + m._get_file_data_size(file)));
    m._file_data_delete(file);
    m._free(file);
    return result;
  }

  loadSave(save) {
    this.withSaveData((file, bytes) => {
      if (bytes.length !== save.length) return;
      bytes.set(save);
      this.m._emulator_read_ext_ram(this.e, file);
    });
  }

  // Sends the save once the game has stopped writing it for a moment.
  checkSave() {
    if (this.m._emulator_was_ext_ram_updated(this.e)) {
      this.saveAt = currentTime + 0.1;
    } else if (this.saveAt && currentTime >= this.saveAt) {
      this.saveAt = 0;
      const data = this.withSaveData((file, bytes) => {
        this.m._emulator_write_ext_ram(this.e, file);
        return bytes.slice().buffer;
      });
      this.port.postMessage({ type: "save", data }, [data]);
    }
  }

  // --- running --------------------------------------------------------------
  applyKeys() {
    const now = this.m._emulator_get_ticks_f64(this.e);
    for (const [name, key] of this.keys) {
      if (!key.queue.length || now - key.changed < MIN_KEY_TICKS) continue;
      if (key.queue[0] && this.keys.get(OPPOSITE[name])?.down) continue;
      key.down = key.queue.shift();
      key.changed = now;
      this.m["_set_joyp_" + name](this.e, key.down ? 1 : 0);
    }
  }

  runBlock() {
    const { m, e } = this;
    this.applyKeys();
    for (;;) {
      const event = m._emulator_run_until_f64(e, m._emulator_get_ticks_f64(e) + FRAME_TICKS);
      if (event & EVENT_NEW_FRAME) this.sendFrame();
      if (event & EVENT_AUDIO_BUFFER_FULL) break;
    }
    // A block can be a sample longer or shorter than BLOCK.
    let n = this.sound.indexOf(UNWRITTEN);
    if (n < 0) n = this.sound.length;
    if (this.fifoEnd + n > this.fifo.length) {
      this.fifo.copyWithin(0, this.fifoStart, this.fifoEnd);
      this.fifoEnd -= this.fifoStart;
      this.fifoStart = 0;
    }
    this.fifo.set(this.sound.subarray(0, n), this.fifoEnd);
    this.fifoEnd += n;
    this.sound.fill(UNWRITTEN, 0, n);
  }

  sendFrame() {
    const frame = this.frames.pop();
    if (!frame) return;                // the page is behind: skip this one
    frame.set(this.screen);
    this.port.postMessage({ type: "frame", pixels: frame.buffer }, [frame.buffer]);
  }

  process(_inputs, outputs) {
    if (!this.ready) return true;
    const out = outputs[0];
    const n = out[0].length;
    try {
      while (this.fifoEnd - this.fifoStart < 2 * n) this.runBlock();
      this.checkSave();
    } catch (e) {
      this.fail(e);
      return false;
    }
    for (let i = 0; i < n; i++) {
      for (let c = 0; c < 2; c++) {
        const x = this.fifo[this.fifoStart++] / 255;
        const y = x - this.cap[c];
        this.cap[c] = x - y * this.charge;
        if (out[c]) out[c][i] = y;
      }
    }
    return true;
  }
}

registerProcessor("twinote-emulator", EmulatorProcessor);
