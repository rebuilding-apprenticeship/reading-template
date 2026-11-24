"""A fixed-capacity least-recently-used cache.

Sits in front of slow lookups (template compilation, tenant settings) where the
working set is small. Not thread-safe: wrap it in a lock if you share it.
"""

from __future__ import annotations

from typing import Callable, Generic, Hashable, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class _Node(Generic[K, V]):
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key: K | None, value: V | None) -> None:
        self.key = key
        self.value = value
        self.prev: _Node[K, V] | None = None
        self.next: _Node[K, V] | None = None


class LRUCache(Generic[K, V]):
    """Holds at most ``capacity`` entries.

    ``get`` and ``put`` both mark a key as the most recently used. When the cache
    is full, ``put`` of a new key evicts the least recently used entry and passes
    it to ``on_evict``.
    """

    def __init__(self, capacity: int, on_evict: Callable[[K, V], None] | None = None) -> None:
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self._on_evict = on_evict
        self._index: dict[K, _Node[K, V]] = {}
        # Sentinels: head.next is the most recently used entry, tail.prev the least.
        self._head: _Node[K, V] = _Node(None, None)
        self._tail: _Node[K, V] = _Node(None, None)
        self._head.next = self._tail
        self._tail.prev = self._head

    def __len__(self) -> int:
        return len(self._index)

    def get(self, key: K, default: V | None = None) -> V | None:
        node = self._index.get(key)
        if node is None:
            return default
        self._unlink(node)
        self._push_front(node)
        return node.value

    def put(self, key: K, value: V) -> None:
        node = self._index.get(key)
        if node is not None:
            node.value = value
            return
        if len(self._index) >= self.capacity:
            lru = self._tail.prev
            self._unlink(lru)
            del self._index[lru.key]
            if self._on_evict is not None:
                self._on_evict(lru.key, lru.value)
        node = _Node(key, value)
        self._index[key] = node
        self._push_front(node)

    def keys(self) -> list[K]:
        """Keys from most to least recently used."""
        out, node = [], self._head.next
        while node is not self._tail:
            out.append(node.key)
            node = node.next
        return out

    def _unlink(self, node: _Node[K, V]) -> None:
        node.prev.next = node.next
        node.next.prev = node.prev

    def _push_front(self, node: _Node[K, V]) -> None:
        node.prev = self._head
        node.next = self._head.next
        self._head.next.prev = node
        self._head.next = node
