/**
 * A fixed-capacity least-recently-used cache.
 *
 * Sits in front of slow lookups (template compilation, tenant settings) where the
 * working set is small.
 */

interface Node<K, V> {
  key: K;
  value: V;
  prev: Node<K, V> | null;
  next: Node<K, V> | null;
}

/**
 * Holds at most `capacity` entries.
 *
 * `get` and `put` both mark a key as the most recently used. When the cache is
 * full, `put` of a new key evicts the least recently used entry and passes it to
 * `onEvict`.
 */
export class LRUCache<K, V> {
  readonly capacity: number;
  private readonly onEvict?: (key: K, value: V) => void;
  private readonly index = new Map<K, Node<K, V>>();
  // Sentinels: head.next is the most recently used entry, tail.prev the least.
  private readonly head: Node<K, V>;
  private readonly tail: Node<K, V>;

  constructor(capacity: number, onEvict?: (key: K, value: V) => void) {
    if (capacity < 1) throw new RangeError("capacity must be at least 1");
    this.capacity = capacity;
    this.onEvict = onEvict;
    this.head = { key: undefined as K, value: undefined as V, prev: null, next: null };
    this.tail = { key: undefined as K, value: undefined as V, prev: null, next: null };
    this.head.next = this.tail;
    this.tail.prev = this.head;
  }

  get size(): number {
    return this.index.size;
  }

  get(key: K, fallback?: V): V | undefined {
    const node = this.index.get(key);
    if (node === undefined) return fallback;
    this.unlink(node);
    this.pushFront(node);
    return node.value;
  }

  put(key: K, value: V): void {
    const existing = this.index.get(key);
    if (existing !== undefined) {
      existing.value = value;
      return;
    }
    if (this.index.size >= this.capacity) {
      const lru = this.tail.prev!;
      this.unlink(lru);
      this.index.delete(lru.key);
      if (this.onEvict) this.onEvict(lru.key, lru.value);
    }
    const node: Node<K, V> = { key, value, prev: null, next: null };
    this.index.set(key, node);
    this.pushFront(node);
  }

  /** Keys from most to least recently used. */
  keys(): K[] {
    const out: K[] = [];
    for (let n = this.head.next!; n !== this.tail; n = n.next!) out.push(n.key);
    return out;
  }

  private unlink(node: Node<K, V>): void {
    node.prev!.next = node.next;
    node.next!.prev = node.prev;
  }

  private pushFront(node: Node<K, V>): void {
    node.prev = this.head;
    node.next = this.head.next;
    this.head.next!.prev = node;
    this.head.next = node;
  }
}
