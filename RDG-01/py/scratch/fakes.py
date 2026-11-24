"""Test doubles for the retry cases: an operation that fails on cue, a fake sleep, a fake clock."""

from __future__ import annotations


class FlakyOp:
    """Each call takes the next outcome: an exception instance is raised, anything else is returned."""

    def __init__(self, outcomes: list, clock: "FakeClock | None" = None, takes: float = 0.0) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self.clock = clock
        self.takes = takes  # seconds each call "takes" on the fake clock

    def __call__(self):
        self.calls += 1
        if self.clock is not None:
            self.clock.now += self.takes
        outcome = self.outcomes.pop(0) if self.outcomes else RuntimeError("FlakyOp ran out of outcomes")
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


class FakeSleep:
    """Records each requested delay and moves the fake clock forward by it, if given one."""

    def __init__(self, clock: FakeClock | None = None) -> None:
        self.delays: list[float] = []
        self.clock = clock

    def __call__(self, seconds: float) -> None:
        self.delays.append(round(seconds, 6))
        if self.clock is not None:
            self.clock.now += seconds
