"""Instruments and sounds.

An instrument does two jobs:
- on a track it sets the channel's voice (duty_env / wave_inst / envelope);
- called like a function it makes a Sound for the song's sound table:
  `lead("E5")`, `wave("E6", beats=2)`, `drums("crash")`.
"""
from dataclasses import dataclass, field
from fractions import Fraction

from .pitch import parse_pitch, show_name
from .timing import to_beats

CH_PULSE1, CH_PULSE2, CH_WAVE, CH_NOISE = range(4)
CHANNELS = {"pulse1": CH_PULSE1, "pulse2": CH_PULSE2, "wave": CH_WAVE, "noise": CH_NOISE}
CHANNEL_NAMES = {v: k for k, v in CHANNELS.items()}
CHANNEL_ASM = ["CH_PULSE1", "CH_PULSE2", "CH_WAVE", "CH_NOISE"]


def channel_id(channel) -> int:
    if isinstance(channel, int) and channel in CHANNEL_NAMES:
        return channel
    if isinstance(channel, str) and channel.lower() in CHANNELS:
        return CHANNELS[channel.lower()]
    raise ValueError(f"unknown channel {channel!r} (pulse1, pulse2, wave, noise)")


def _byte(name, value, lo=0, hi=255):
    if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
        raise ValueError(f"{name} must be an int {lo}-{hi}, got {value!r}")
    return value


@dataclass(frozen=True)
class Sound:
    """One sound-table entry before its length is converted to frames.

    `value` is the pitch (pulse, wave) or the NR43 value (noise); `duty` is the
    duty (pulse) or the wave volume code (wave). Give the length as `beats` or
    `frames`; with neither, the user of the sound decides (a chart note derived
    from a track uses the note's length, everything else one beat).
    """
    channel: int
    value: int
    duty: int = 0
    env: int = 0
    wave: tuple[int, ...] | None = None
    beats: Fraction | None = None
    frames: int | None = None
    desc: str = field(default="", compare=False)

    def with_length(self, beats=None, frames=None) -> "Sound":
        """A copy with a length, unless this sound already has one."""
        if self.beats is not None or self.frames is not None:
            return self
        return Sound(self.channel, self.value, self.duty, self.env, self.wave,
                     None if beats is None else to_beats(beats), frames, self.desc)


class Silent:
    """`SILENT`: a sound slot that plays nothing (SOUND_SILENT in the song data).

    Use it wherever a sound goes. D-pad taps and holds without a sound are
    silent by default: the D-pad is a shifter for the buttons.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self):
        return "SILENT"

    def __reduce__(self):
        return (Silent, ())


SILENT = Silent()


def _length(beats, frames):
    if beats is not None and frames is not None:
        raise ValueError("give a sound length in beats or in frames, not both")
    if beats is not None:
        beats = to_beats(beats)
        if beats <= 0:
            raise ValueError("sound length must be positive")
    if frames is not None:
        _byte("sound frames", frames, 1, 255)
    return beats, frames


class Instrument:
    kind = ""
    channels: tuple[int, ...] = ()

    def setup(self, channel: int, state: dict) -> list[tuple]:
        """Commands that switch `channel` to this voice, given the current state."""
        raise NotImplementedError


class Pulse(Instrument):
    """Square wave. duty 0-3 (12.5/25/50/75 %), env = NRx2 envelope byte.

    `sweep` (NR10) only applies on pulse1. `channel` is where its sounds play.
    """
    kind = "pulse"
    channels = (CH_PULSE1, CH_PULSE2)

    def __init__(self, duty=2, env=0xF3, *, sweep=None, channel="pulse1", name=None):
        self.duty = _byte("duty", duty, 0, 3)
        self.env = _byte("env", env)
        self.sweep = None if sweep is None else _byte("sweep", sweep, 0, 127)
        self.channel = channel_id(channel)
        if self.channel not in self.channels:
            raise ValueError("Pulse sounds play on pulse1 or pulse2")
        self.name = name or f"pulse d{duty} ${env:02X}"

    def setup(self, channel, state):
        out = []
        if state.get("duty_env") != (self.duty, self.env):
            out.append(("duty_env", self.duty, self.env))
            state["duty_env"] = (self.duty, self.env)
        if channel == CH_PULSE1:
            sweep = self.sweep or 0
            if state.get("sweep", 0) != sweep:
                out.append(("sweep", sweep))
                state["sweep"] = sweep
        return out

    def __call__(self, pitch, beats=None, frames=None, channel=None) -> Sound:
        p = parse_pitch(pitch)
        ch = self.channel if channel is None else channel_id(channel)
        if ch not in self.channels:
            raise ValueError("Pulse sounds play on pulse1 or pulse2")
        beats, frames = _length(beats, frames)
        return Sound(ch, p, self.duty, self.env, None, beats, frames, f"{self.name} {show_name(p)}")

    def __repr__(self):
        return f"Pulse(duty={self.duty}, env=${self.env:02X})"


def _nibbles(samples):
    return tuple((samples[i] << 4) | samples[i + 1] for i in range(0, 32, 2))


# Stock wave patterns (16 bytes = 32 4-bit samples).
WAVE_TRIANGLE = _nibbles([*range(16), *range(15, -1, -1)])
WAVE_SAW = _nibbles([i // 2 for i in range(32)])
WAVE_SQUARE = _nibbles([15] * 16 + [0] * 16)
WAVE_SINE = _nibbles([8, 9, 11, 12, 13, 14, 15, 15, 15, 15, 15, 14, 13, 12, 11, 9,
                      8, 6, 4, 3, 2, 1, 0, 0, 0, 0, 0, 1, 2, 3, 4, 6])


class Wave(Instrument):
    """Wave channel voice. `pattern` = 16 bytes (or 32 samples 0-15);
    `volume` = NR32 code: 0 mute, 1 100 %, 2 50 %, 3 25 %."""
    kind = "wave"
    channels = (CH_WAVE,)

    def __init__(self, pattern=WAVE_TRIANGLE, volume=1, *, name=None):
        pattern = list(pattern)
        if len(pattern) == 32:
            for s in pattern:
                _byte("wave sample", s, 0, 15)
            pattern = list(_nibbles(pattern))
        if len(pattern) != 16:
            raise ValueError("wave pattern must be 16 bytes (or 32 samples 0-15)")
        self.pattern = tuple(_byte("wave byte", b) for b in pattern)
        self.volume = _byte("wave volume", volume, 0, 3)
        self.name = name or "wave"

    def setup(self, channel, state):
        key = (self.pattern, self.volume)
        if state.get("wave") == key:
            return []
        state["wave"] = key
        return [("wave_inst", self.pattern, self.volume)]

    def __call__(self, pitch, beats=None, frames=None) -> Sound:
        p = parse_pitch(pitch)
        beats, frames = _length(beats, frames)
        return Sound(CH_WAVE, p, self.volume, 0, self.pattern, beats, frames,
                     f"{self.name} {show_name(p)}")

    def __repr__(self):
        return f"Wave(volume={self.volume})"


@dataclass(frozen=True)
class Drum:
    """One noise sound: NR43 (clock shift, width, divisor) and NR42 envelope."""
    nr43: int
    env: int
    name: str = field(default="", compare=False)

    def __post_init__(self):
        _byte("nr43", self.nr43)
        _byte("env", self.env)


STANDARD_KIT = {
    "kick": Drum(0x71, 0xF1, "kick"),
    "snare": Drum(0x22, 0xD2, "snare"),
    "hat": Drum(0x00, 0x71, "hat"),
    "open": Drum(0x10, 0xA3, "open"),
    "crash": Drum(0x13, 0xF5, "crash"),
    "tom": Drum(0x5C, 0xE2, "tom"),
}
KIT_ALIASES = {"k": "kick", "s": "snare", "h": "hat", "o": "open", "c": "crash", "t": "tom"}


class Noise(Instrument):
    """A drum kit for the noise channel.

    `Noise()` is the standard kit (kick/k, snare/s, hat/h, open/o, crash/c,
    tom/t). Add or replace drums with keywords: `Noise(clap=Drum(0x31, 0xC1))`
    or `Noise(clap=(0x31, 0xC1))`; pass `standard=False` for an empty kit.
    """
    kind = "noise"
    channels = (CH_NOISE,)

    def __init__(self, *, standard=True, name=None, **drums):
        self.drums: dict[str, Drum] = dict(STANDARD_KIT) if standard else {}
        self.aliases = dict(KIT_ALIASES) if standard else {}
        for key, d in drums.items():
            if isinstance(d, tuple):
                d = Drum(*d)
            if not isinstance(d, Drum):
                raise ValueError(f"drum {key!r} must be a Drum or (nr43, env)")
            self.drums[key] = Drum(d.nr43, d.env, key)
            self.aliases.pop(key, None)
        self.name = name or "noise"

    def drum(self, name: str) -> Drum:
        key = self.aliases.get(name, name)
        if key not in self.drums:
            raise ValueError(f"unknown drum {name!r} (kit has: {', '.join(self.drums)})")
        return self.drums[key]

    def setup(self, channel, state):
        return []  # the envelope is set per hit (see Drum)

    def __call__(self, drum, beats=None, frames=None) -> Sound:
        d = self.drum(drum) if isinstance(drum, str) else drum
        beats, frames = _length(beats, frames)
        return Sound(CH_NOISE, d.nr43, 0, d.env, None, beats, frames, f"{self.name} {d.name}")

    def __repr__(self):
        return f"Noise({', '.join(self.drums)})"
