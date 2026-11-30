"""CLI: python -m songc SCORE.py [-o OUT.asm] [--flat]

The score is run as a Python script; it must leave a Song in a variable named
`song` (or create exactly one Song).
"""
import argparse
import os
import pathlib
import re
import runpy
import sys
import warnings

from .errors import SongError
from .song import Song

_ASM_NAME = re.compile(r"^\s*song_begin\s+(\w+)\s*,", re.M)
_PY_NAME = re.compile(r"""Song\(\s*name\s*=\s*["'](\w+)["']""")


def load_song(path: str) -> Song:
    ns = runpy.run_path(path, run_name="__songc__")
    song = ns.get("song")
    if not isinstance(song, Song):
        found = [v for v in ns.values() if isinstance(v, Song)]
        if len(found) != 1:
            raise SongError(f"{path}: define the song as `song = Song(...)`")
        song = found[0]
    song.score = pathlib.Path(path)
    return song


def other_song_names(score: pathlib.Path) -> dict[str, str]:
    """Song names used by the other songs next to the score (name -> file)."""
    names = {}
    for p in sorted(score.parent.iterdir()):
        if p.resolve() == score.resolve():
            continue
        if p.suffix == ".asm":
            found = _ASM_NAME.findall(p.read_text(encoding="utf-8", errors="replace"))
        elif p.suffix == ".py":
            found = _PY_NAME.findall(p.read_text(encoding="utf-8", errors="replace"))
        else:
            continue
        for n in found:
            names.setdefault(n, str(p))
    return names


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m songc", description="Compile a Python score to song assembly.")
    ap.add_argument("score", help="score file, e.g. songs/first_steps.py")
    ap.add_argument("-o", "--output", help="output .asm (default: stdout)")
    ap.add_argument("--flat", action="store_true", help="no loop/call compression (for debugging)")
    args = ap.parse_args(argv)
    score = pathlib.Path(args.score)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            song = load_song(str(score))
            used = other_song_names(score)
            if song.name in used:
                raise SongError(f"song name {song.name!r} is already used by {used[song.name]}")
            asm = song.compile(source=score.as_posix(), fold=not args.flat)
        except SongError as e:
            for w in caught:
                print(f"{score}: warning: {w.message}", file=sys.stderr)
            print(f"{score}: error: {e}", file=sys.stderr)
            return 1
    for w in caught:
        print(f"{score}: warning: {w.message}", file=sys.stderr)

    if args.output:
        out = pathlib.Path(args.output)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(asm, encoding="utf-8")
        os.replace(tmp, out)
    else:
        sys.stdout.write(asm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
