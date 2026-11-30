// The web player's page: keys, picture, save. The game and its sound run in
// emulator-worklet.js.
"use strict";

const ROM = document.documentElement.dataset.rom;
// Every project page of an account shares one localStorage, so the key says
// which game the save is for.
const SAVE_KEY = "twinote-rhythm:save:" + ROM;
const VOLUME_KEY = "twinote-rhythm:volume";

// Physical keys (KeyboardEvent.code), so they are in the same place on every
// keyboard layout. The buttons are in the order of the game's lanes.
const KEYBOARD = {
  KeyW: "up", KeyA: "left", KeyS: "down", KeyD: "right",
  ArrowUp: "up", ArrowLeft: "left", ArrowDown: "down", ArrowRight: "right",
  KeyJ: "select", KeyK: "start", KeyL: "B", Semicolon: "A",
  KeyZ: "select", KeyX: "start", KeyC: "B", KeyV: "A",
};
// The standard gamepad: the left, top, bottom and right face buttons.
const GAMEPAD = {
  12: "up", 13: "down", 14: "left", 15: "right",
  2: "select", 3: "start", 0: "B", 1: "A", 8: "select", 9: "start",
};
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };

const $ = (id) => document.getElementById(id);
const canvas = $("screen");
const draw = canvas.getContext("2d", { alpha: false, desynchronized: true });
const overlay = $("overlay");

let audio = null;
let node = null;
let gain = null;

// --- storage (may be blocked: then nothing is kept) ---------------------------
function load(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}
function store(key, value) {
  try { localStorage.setItem(key, value); } catch { /* not kept */ }
}
function loadSave() {
  try {
    const text = load(SAVE_KEY);
    return text ? Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer : null;
  } catch {
    return null;
  }
}
function storeSave(data) {
  store(SAVE_KEY, btoa(String.fromCharCode(...new Uint8Array(data))));
}

// --- keys ---------------------------------------------------------------------
const sources = new Map();             // key -> who holds it ("KeyA", "pad0:12"...)
const order = [];                      // held D-pad keys, the last pressed last
const sent = new Set();                // keys the game has down

function setKey(key, source, down) {
  let s = sources.get(key);
  if (!s) sources.set(key, s = new Set());
  if (down) s.add(source); else s.delete(source);
  if (OPPOSITE[key]) {
    const i = order.indexOf(key);
    if (!s.size && i >= 0) order.splice(i, 1);
    if (s.size && i < 0) order.push(key);
  }
  sendKeys();
}

// A real D-pad can't have opposite directions down: the last pressed one wins.
function isDown(key) {
  if (!sources.get(key)?.size) return false;
  const other = OPPOSITE[key];
  return !other || order.indexOf(other) < order.indexOf(key);
}

function sendKeys() {
  if (!node) return;
  const keys = [...sources.keys()].filter((k) => isDown(k) !== sent.has(k));
  // releases first, so a roll from a direction to another never adds them up
  for (const down of [false, true]) {
    for (const key of keys) {
      if (isDown(key) !== down) continue;
      if (down) sent.add(key); else sent.delete(key);
      node.port.postMessage({ type: "key", key, down });
    }
  }
}

function releaseAll() {
  for (const s of sources.values()) s.clear();
  order.length = 0;
  sendKeys();
}

addEventListener("keydown", (e) => {
  const key = KEYBOARD[e.code];
  if (!key || e.ctrlKey || e.altKey || e.metaKey) return;
  if (!running()) return;
  e.preventDefault();
  if (!e.repeat) setKey(key, e.code, true);
});
addEventListener("keyup", (e) => {
  if (KEYBOARD[e.code]) setKey(KEYBOARD[e.code], e.code, false);
});
addEventListener("blur", releaseAll);

// Gamepads have no events for buttons: look often, so a press isn't late.
function pollGamepads() {
  if (!running()) return;
  for (const pad of navigator.getGamepads?.() ?? []) {
    if (!pad || pad.mapping !== "standard") continue;
    for (const [button, key] of Object.entries(GAMEPAD)) {
      const source = `pad${pad.index}:${button}`;
      const down = !!pad.buttons[button]?.pressed;
      if (down !== !!sources.get(key)?.has(source)) setKey(key, source, down);
    }
  }
}
setInterval(pollGamepads, 4);

// Touch: a finger presses what it is over, and can slide to something else.
const touches = new Map();             // pointerId -> keys it holds

function dpadKeys(x, y) {
  const r = $("dpad").getBoundingClientRect();
  const dx = (x - r.left - r.width / 2) / (r.width / 2);
  const dy = (y - r.top - r.height / 2) / (r.height / 2);
  if (Math.hypot(dx, dy) < 0.2) return [];
  const side = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) & 7;
  return [["right"], ["right", "down"], ["down"], ["left", "down"],
          ["left"], ["left", "up"], ["up"], ["right", "up"]][side];
}

function touchKeys(e) {
  if (e.currentTarget === $("dpad")) return dpadKeys(e.clientX, e.clientY);
  const under = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-key]");
  return under ? [under.dataset.key] : [];
}

function touch(e, keys) {
  e.preventDefault();
  const source = "touch" + e.pointerId;
  const before = touches.get(e.pointerId) ?? [];
  for (const k of before) if (!keys.includes(k)) setKey(k, source, false);
  for (const k of keys) if (!before.includes(k)) setKey(k, source, true);
  touches.set(e.pointerId, keys);
  for (const el of document.querySelectorAll("[data-key]")) {
    el.classList.toggle("down", isDown(el.dataset.key));
  }
}

for (const pad of [$("dpad"), $("buttons")]) {
  pad.addEventListener("pointerdown", (e) => {
    pad.setPointerCapture(e.pointerId);
    touch(e, touchKeys(e));
  });
  pad.addEventListener("pointermove", (e) => {
    if (touches.has(e.pointerId)) touch(e, touchKeys(e));
  });
  for (const end of ["pointerup", "pointercancel"]) {
    pad.addEventListener(end, (e) => {
      touch(e, []);
      touches.delete(e.pointerId);
    });
  }
  pad.addEventListener("contextmenu", (e) => e.preventDefault());
}

// --- picture ------------------------------------------------------------------
let next = null;                       // the newest frame not drawn yet

function giveBack(pixels) {
  node?.port.postMessage({ type: "frame-done", pixels }, [pixels]);
}

function showFrame(pixels) {
  if (next) giveBack(next);
  else requestAnimationFrame(() => {
    draw.putImageData(new ImageData(new Uint8ClampedArray(next), 160, 144), 0, 0);
    giveBack(next);
    next = null;
  });
  next = pixels;
}

// --- start, pause, volume -----------------------------------------------------
function running() {
  return node !== null && audio.state === "running";
}

function showOverlay(text, button = true) {
  overlay.hidden = false;
  overlay.textContent = text;
  overlay.disabled = !button;
}

function fail(message) {
  node = null;
  audio?.close();
  showOverlay("It can't run here: " + message, false);
}

async function bytes(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.arrayBuffer();
}

// Loaded before the click, so that the game starts at once.
const files = Promise.all([bytes("binjgb.wasm"), bytes(ROM)]);
files.catch((e) => fail(e.message));

async function start() {
  if (!window.AudioWorkletNode) throw new Error("this browser has no AudioWorklet");
  audio = new AudioContext({ latencyHint: "interactive" });
  audio.onstatechange = () => {
    if (node && audio.state !== "running" && !document.hidden) showOverlay("Click to continue");
    if (audio.state === "running" && node) overlay.hidden = true;
  };
  const [[wasm, rom]] = await Promise.all([files, audio.audioWorklet.addModule("emulator-worklet.js")]);
  const emulator = new AudioWorkletNode(audio, "twinote-emulator", {
    numberOfInputs: 0, outputChannelCount: [2],
    processorOptions: { wasm, rom, save: loadSave() },
  });
  gain = audio.createGain();
  setVolume();
  emulator.connect(gain).connect(audio.destination);
  emulator.onprocessorerror = () => fail("the emulator stopped");
  emulator.port.onmessage = ({ data }) => {
    if (data.type === "frame") showFrame(data.pixels);
    else if (data.type === "save") storeSave(data.data);
    else if (data.type === "error") fail(data.message);
    else if (data.type === "ready") overlay.hidden = true;
  };
  node = emulator;
  await audio.resume();
}

overlay.addEventListener("click", () => {
  if (node) {
    audio.resume();
  } else if (!audio) {
    showOverlay("Loading…", false);
    start().catch((e) => fail(e.message));
  }
  overlay.blur();
});

document.addEventListener("visibilitychange", () => {
  if (!node) return;
  releaseAll();
  if (document.hidden) audio.suspend(); else audio.resume();
});

function setVolume() {
  const v = Number($("volume").value);
  if (gain) gain.gain.value = v * v;   // closer to how loud it sounds
}
$("volume").value = load(VOLUME_KEY) ?? "0.8";
$("volume").addEventListener("input", () => {
  setVolume();
  store(VOLUME_KEY, $("volume").value);
});

setInterval(() => {
  if (!running()) return;
  const ms = 1000 * (audio.baseLatency + (audio.outputLatency || 0));
  $("latency").textContent = `Sound delay of this browser and device: about ${Math.round(ms)} ms.`;
}, 2000);
