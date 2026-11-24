/**
 * Your edge-case inputs for lruCache.ts.
 *
 * Each case is a function with no arguments. Whatever it returns is recorded; if
 * it throws, the error name and message are recorded. Add your three cases to
 * `cases`, and give each a name you also use in the Predictions table of
 * RDG-01/READING-lru.md. Cases whose names start with "example" don't count.
 */
import { LRUCache } from "../lruCache.ts";

export const cases: Record<string, () => unknown> = {
  examplePutThenGet() {
    const cache = new LRUCache<string, number>(2);
    cache.put("a", 1);
    return [cache.get("a"), cache.size];
  },
};
