"""Your edge-case inputs for retry.py.

Each case is a function with no arguments. Whatever it returns is recorded; if it
raises, the exception type and message are recorded. Add your three cases, list
them in CASES, and give each a name you also use in the Predictions table of
RDG-01/READING-retry.md. Cases whose names start with example_ don't count.

fakes.py has FlakyOp (fails on cue), FakeSleep (records delays) and FakeClock.
"""

from fakes import FakeClock, FakeSleep, FlakyOp
from retry import retry


def example_succeeds_second_time():
    op = FlakyOp([TimeoutError("slow"), "ok"])
    sleep = FakeSleep()
    result = retry(op, sleep=sleep, rand=lambda: 1.0)
    return result, op.calls, sleep.delays


CASES = [example_succeeds_second_time]
