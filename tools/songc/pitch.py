"""Pitch names. C2 = 0 ... B7 = 71, the same numbering as song.inc."""
import re

NUM_PITCHES = 72
_ASM = ["C_", "Cs", "D_", "Ds", "E_", "F_", "Fs", "G_", "Gs", "A_", "As", "B_"]
_SHOW = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACC = {"": 0, "_": 0, "#": 1, "s": 1, "b": -1}

_PITCH = re.compile(r"^([A-Ga-g])([#sb_]?)(\d)$")
_CLASS = re.compile(r"^([A-Ga-g])([#sb_]?)$")


def parse_pitch(value) -> int:
    """'C5', 'F#4', 'Fs4', 'Bb3', 'C_4' or an int 0-71 -> pitch number."""
    if isinstance(value, int) and not isinstance(value, bool):
        p = value
    elif isinstance(value, str) and (m := _PITCH.match(value.strip())):
        letter, acc, octave = m.groups()
        p = (int(octave) - 2) * 12 + _BASE[letter.upper()] + _ACC[acc]
    else:
        raise ValueError(f"not a pitch: {value!r} (write e.g. C5, F#4, Bb3)")
    if not 0 <= p < NUM_PITCHES:
        raise ValueError(f"pitch {value!r} out of range (C2-B7)")
    return p


def parse_pitch_class(value: str) -> int | None:
    """'C', 'F#', 'Bb' -> 0-11; None if `value` is not a bare pitch class."""
    m = _CLASS.match(value.strip())
    if not m:
        return None
    letter, acc = m.groups()
    return (_BASE[letter.upper()] + _ACC[acc]) % 12


def asm_name(p: int) -> str:
    """Constant name from song.inc: 26 -> 'D_4', 37 -> 'Cs5'."""
    return f"{_ASM[p % 12]}{p // 12 + 2}"


def show_name(p: int) -> str:
    """Human name: 37 -> 'C#5'."""
    return f"{_SHOW[p % 12]}{p // 12 + 2}"
