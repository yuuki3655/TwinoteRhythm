"""Errors and warnings raised by songc."""


class SongError(Exception):
    """A mistake in the score (bad notes, bad song settings, too much data)."""


class ChartError(SongError):
    """The chart breaks a rule. `problems` lists every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        lines = "\n".join(f"  {p}" for p in problems)
        super().__init__(f"chart has {len(problems)} problem(s):\n{lines}")


class SongWarning(UserWarning):
    """Something that compiles but probably does not do what you want."""


class ChartWarning(SongWarning):
    """A chart pattern that is allowed but probably not intended."""
