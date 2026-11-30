"""Shrink a channel's command list with loop_begin/loop_end and call_pat.

The input is the fully unrolled stream (every note with its exact frame
length). Only runs that are byte-for-byte identical are folded, so the
output plays exactly the same frames as the input:

1. Loops: the best "body repeated N times in a row" is folded first, then
   the parts before and after it, until nothing saves bytes. Loops are not
   nested (one loop level per channel).
2. Calls: a run that occurs several times (outside or inside loop bodies) is
   moved into a subroutine ending in ret_pat, when that saves bytes.
   Subroutines contain no loops and no calls (one call level per channel).
"""
from dataclasses import dataclass, field
from fractions import Fraction

SIZES = {"note": 2, "rest": 2, "tie": 2, "duty_env": 3, "wave_inst": 4, "noise_hit": 3,
         "envelope": 2, "pan": 2, "sweep": 2}
LOOP_COST = 3      # loop_begin n (2) + loop_end (1)
CALL_SIZE = 3      # call_pat addr
RET_SIZE = 1       # ret_pat
MAX_LOOP_BODY = 64     # tokens
MAX_SUB_LEN = 48       # tokens


@dataclass(eq=False)
class Tok:
    """One command. `op` is e.g. ("note", 24, 30); beat/frame are where it
    first plays (for comments only)."""
    op: tuple
    beat: Fraction | None = None
    frame: int | None = None

    @property
    def size(self) -> int:
        return SIZES[self.op[0]]


@dataclass(eq=False)
class Loop:
    count: int
    body: list  # of Tok | Call
    beat: Fraction | None = None
    frame: int | None = None


@dataclass(eq=False)
class Call:
    sub: int
    beat: Fraction | None = None
    frame: int | None = None


@dataclass
class Compressed:
    items: list            # Tok | Loop | Call
    subs: list = field(default_factory=list)  # list of list[Tok]


def _size(seq) -> int:
    total = 0
    for t in seq:
        if isinstance(t, Tok):
            total += t.size
        elif isinstance(t, Call):
            total += CALL_SIZE
        else:
            total += LOOP_COST + _size(t.body)
    return total


def stream_size(c: Compressed) -> int:
    return _size(c.items) + sum(_size(s) + RET_SIZE for s in c.subs)


def _fold_loops(seq: list[Tok]) -> list:
    n = len(seq)
    if n < 2:
        return list(seq)
    ops = [t.op for t in seq]
    prefix = [0]
    for t in seq:
        prefix.append(prefix[-1] + t.size)
    best = None  # (saving, i, p, count)
    for p in range(1, min(MAX_LOOP_BODY, n // 2) + 1):
        i = 0
        while i + 2 * p <= n:
            body = ops[i:i + p]
            c = 1
            while c < 255 and i + (c + 1) * p <= n and ops[i + c * p:i + (c + 1) * p] == body:
                c += 1
            if c >= 2:
                saving = (c - 1) * (prefix[i + p] - prefix[i]) - LOOP_COST
                if best is None or saving > best[0]:
                    best = (saving, i, p, c)
            i += 1
    if best is None or best[0] <= 0:
        return list(seq)
    _, i, p, c = best
    body = seq[i:i + p]
    loop = Loop(c, list(body), body[0].beat, body[0].frame)
    return _fold_loops(seq[:i]) + [loop] + _fold_loops(seq[i + c * p:])


def _segments(items):
    """Yield (container, start, end) for each run of plain Toks."""
    def runs(container):
        start = None
        for k, t in enumerate(container):
            if isinstance(t, Tok):
                if start is None:
                    start = k
            else:
                if start is not None:
                    yield container, start, k
                    start = None
                if isinstance(t, Loop):
                    yield from runs(t.body)
        if start is not None:
            yield container, start, len(container)
    yield from runs(items)


def _extract_calls(items: list) -> tuple[list, list]:
    subs: list[list[Tok]] = []
    while True:
        occurrences: dict[tuple, list] = {}
        sizes: dict[tuple, int] = {}
        for seg_id, (cont, a, b) in enumerate(_segments(items)):
            ops = [t.op for t in cont[a:b]]
            sz = [SIZES[o[0]] for o in ops]
            for i in range(len(ops)):
                total = sz[i]
                for L in range(2, min(MAX_SUB_LEN, len(ops) - i) + 1):
                    total += sz[i + L - 1]
                    key = tuple(ops[i:i + L])
                    occurrences.setdefault(key, []).append((seg_id, i))
                    sizes[key] = total
        best = None  # (saving, size, -first, key, picks)
        for key, occ in occurrences.items():
            if len(occ) < 2:
                continue
            size = sizes[key]
            if size <= CALL_SIZE:
                continue
            L = len(key)
            picks, last = [], {}
            for seg_id, i in occ:  # occ is in stream order
                if i >= last.get(seg_id, -1):
                    picks.append((seg_id, i))
                    last[seg_id] = i + L
            k = len(picks)
            saving = k * (size - CALL_SIZE) - (size + RET_SIZE)
            if saving <= 0:
                continue
            rank = (saving, size)
            if best is None or rank > best[0]:
                best = (rank, key, picks)
        if best is None:
            return items, subs
        _, key, picks = best
        sub_id = len(subs)
        segs = list(_segments(items))
        first = segs[picks[0][0]]
        subs.append(list(first[0][first[1] + picks[0][1]:first[1] + picks[0][1] + len(key)]))
        # Replace from the back of each list so earlier indices stay valid.
        by_container: dict[int, tuple] = {}
        for seg_id, i in picks:
            cont, a, _ = segs[seg_id]
            by_container.setdefault(id(cont), (cont, []))[1].append(a + i)
        for cont, starts in by_container.values():
            for s in sorted(starts, reverse=True):
                t0 = cont[s]
                cont[s:s + len(key)] = [Call(sub_id, t0.beat, t0.frame)]


def compress(tokens: list[Tok]) -> Compressed:
    items = _fold_loops(tokens)
    items, subs = _extract_calls(items)
    # Number subroutines in order of first use.
    order: list[int] = []

    def visit(seq):
        for t in seq:
            if isinstance(t, Call) and t.sub not in order:
                order.append(t.sub)
            elif isinstance(t, Loop):
                visit(t.body)
    visit(items)
    remap = {old: new for new, old in enumerate(order)}

    def renumber(seq):
        for t in seq:
            if isinstance(t, Call):
                t.sub = remap[t.sub]
            elif isinstance(t, Loop):
                renumber(t.body)
    renumber(items)
    return Compressed(items, [subs[old] for old in order])


def expand(c: Compressed) -> list[tuple]:
    """The flat op list the compressed stream plays (for checking)."""
    out = []

    def run(seq):
        for t in seq:
            if isinstance(t, Tok):
                out.append(t.op)
            elif isinstance(t, Call):
                out.extend(s.op for s in c.subs[t.sub])
            else:
                for _ in range(t.count):
                    run(t.body)
    run(c.items)
    return out


TIMED = {"note", "rest", "tie", "noise_hit"}


def trace(c: Compressed) -> list[tuple]:
    """Every command in the order the driver reads it, control commands
    included (loop_begin, loop_end once per pass, call_pat, ret_pat)."""
    out = []

    def run(seq):
        for t in seq:
            if isinstance(t, Tok):
                out.append(t.op)
            elif isinstance(t, Call):
                out.append(("call_pat", t.sub))
                out.extend(s.op for s in c.subs[t.sub])
                out.append(("ret_pat",))
            else:
                out.append(("loop_begin", t.count))
                for _ in range(t.count):
                    run(t.body)
                    out.append(("loop_end",))
    run(c.items)
    return out


def longest_untimed_run(ops: list[tuple]) -> tuple[int, int]:
    """(length, start index) of the longest run of commands without a timed
    command (note, rest, tie, noise_hit) that is followed by a timed one.
    A run at the very end (before end_channel) delays nothing and is ignored."""
    best = (0, 0)
    run, start = 0, 0
    for i, op in enumerate(ops):
        if op[0] in TIMED:
            if run > best[0]:
                best = (run, start)
            run = 0
        else:
            if run == 0:
                start = i
            run += 1
    return best
