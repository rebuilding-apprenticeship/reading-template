"""Your edge-case inputs for lru_cache.py.

Each case is a function with no arguments. Whatever it returns is recorded; if it
raises, the exception type and message are recorded. Add your three cases, list
them in CASES, and give each a name you also use in the Predictions table of
RDG-01/READING-lru.md. Cases whose names start with example_ don't count.
"""

from lru_cache import LRUCache


def example_put_then_get():
    cache = LRUCache(2)
    cache.put("a", 1)
    return cache.get("a"), len(cache)


CASES = [example_put_then_get]
