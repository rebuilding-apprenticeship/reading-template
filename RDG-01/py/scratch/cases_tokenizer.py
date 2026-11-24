"""Your edge-case inputs for config_tokenizer.py.

Each case is a function with no arguments. Whatever it returns is recorded; if it
raises, the exception type and message are recorded. Add your three cases, list
them in CASES, and give each a name you also use in the Predictions table of
RDG-01/READING-tokenizer.md. Cases whose names start with example_ don't count.
"""

from config_tokenizer import tokenize


def short(tokens):
    """(kind, text) pairs, which are easier to read than Token objects."""
    return [(t.kind, t.text) for t in tokens]


def example_one_pair():
    return short(tokenize("[server]\nport = 8080\n"))


CASES = [example_one_pair]
