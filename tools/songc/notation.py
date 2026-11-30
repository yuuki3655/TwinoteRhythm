"""Note strings: "C5/8 E5 G5/4 r/4 | ~/2 k/8*4".

Token = HEAD[DURATION][*COUNT], separated by spaces.
  HEAD      C5, F#4, Bb3 (pitch) | a drum name (noise) | r (rest) | ~ (tie:
            lengthen the previous note) | `|` (bar line, ignored)
  DURATION  /N   note value: /1 whole (4 beats), /4 quarter (1 beat), /8 ...
            /N.  dotted (x1.5), /N.. double dotted (x1.75), /Nt triplet (x2/3)
            :B   B beats: :3, :1.5, :1/3
            omitted: same as the previous token
  *COUNT    repeat the token COUNT times: h/8*4
"""
import re
from fractions import Fraction

_TOKEN = re.compile(
    r"^(?P<head>[^/:*]+)"
    r"(?:/(?P<val>\d+)(?P<mod>\.{1,2}|t)?|:(?P<beats>\d+(?:\.\d+)?(?:/\d+)?))?"
    r"(?:\*(?P<count>\d+))?$"
)
_MOD = {None: Fraction(1), ".": Fraction(3, 2), "..": Fraction(7, 4), "t": Fraction(2, 3)}


class NotationError(ValueError):
    pass


def parse(text: str, default: Fraction):
    """Yield (head, beats) per token; `default` is the starting duration.

    Returns (list of (head, beats), last duration).
    """
    out = []
    dur = default
    for tok in text.split():
        if tok == "|":
            continue
        m = _TOKEN.match(tok)
        if not m:
            raise NotationError(f"bad note {tok!r}")
        if m["val"] is not None:
            val = int(m["val"])
            if val == 0:
                raise NotationError(f"bad note value in {tok!r}")
            dur = Fraction(4, val) * _MOD[m["mod"]]
        elif m["beats"] is not None:
            dur = Fraction(m["beats"])
            if dur <= 0:
                raise NotationError(f"zero length in {tok!r}")
        count = int(m["count"]) if m["count"] else 1
        if count < 1:
            raise NotationError(f"bad repeat count in {tok!r}")
        out += [(m["head"], dur)] * count
    return out, dur
