# walkv (Java)

A key-value store made durable by a write-ahead log: length-prefixed, CRC32-checked records; replay that drops a torn tail and stops on corruption in the middle; compaction into a snapshot and a new segment. The same job as your FND-04 `kvd` storage, written by someone else, in Java 17+. No build tool, no dependencies: plain `javac`.

| File | What it does |
|---|---|
| `src/walkv/Record.java` | the record format: `encode`, `decodeAt` |
| `src/walkv/Disk.java` | the file-system interface the store uses |
| `src/walkv/OsDisk.java` | the real one, over `FileChannel` |
| `src/walkv/Store.java` | the store: recovery, `put`/`delete`/`get`, the committer thread, compaction. **Most of your reading is here.** |
| `src/walkv/sim/SimDisk.java` | a pretend disk for crash tests: it remembers what was synced. Read its top comment; the rest is support |
| `src/demo/Main.java` | the demo program: `demo` on a real directory, `crash` on the pretend disk |
| `expected-output/demo.txt`, `crash.txt` | what the two modes print, captured, in case you can't run Java |

Run: `python run.py run RDG-09 demo` (or `crash`). Your codespace has JDK 17+; on your own machine, install it, or read `expected-output/`. The output is the same every run.

**Run `demo` whenever you like. Run `crash` (or open `expected-output/crash.txt`) only after you've written up the durability bug.** It's there to confirm what you found by reading.

## Reading guide: the Java you'll meet

Not a tutorial. Just what this code relies on.

**Exceptions, checked and unchecked.** Failures are thrown. `IOException` is *checked*: a method that can throw it must say `throws IOException`, and every caller must either catch it or declare it too. The compiler enforces this, which is why `IOException` appears on almost every signature here. `RuntimeException`s are unchecked. A `catch` block that does nothing swallows the failure for good. `try { … } finally { … }` runs the `finally` block however the `try` ends.

**try-with-resources.** `try (A a = …; B b = new B(a)) { … }` closes `b`, then `a`, when the block ends, normally or by exception. If `close()` throws, that exception propagates (or, if the block already threw, is attached to that one as "suppressed"). Closing a wrapper stream usually closes the stream inside it too.

**Streams wrap streams.** `new DataOutputStream(new BufferedOutputStream(file))` is a chain: each one adds a feature and passes bytes to the next. `BufferedOutputStream` collects bytes in a buffer in the JVM's memory. `CheckedOutputStream` computes a checksum of what passes through. `DataOutputStream.writeInt` writes four bytes, big-endian.

**Concurrency.** A `Thread` runs a `Runnable` (here a method reference, `this::commitLoop`). The JVM doesn't exit while a non-daemon thread is alive. `LinkedBlockingQueue`: `take()` blocks until there's an item, `poll()` returns `null` at once if there isn't, `add()` never blocks. `CompletableFuture<Void>`: one thread calls `complete(null)` or `completeExceptionally(e)`; another blocks in `get()`, which throws `ExecutionException` wrapping the original cause, or `InterruptedException` if its own thread is interrupted. `ReentrantReadWriteLock`: many readers or one writer; always `lock()` then `try { … } finally { unlock(); }`. `synchronized` methods hold the object's monitor. `volatile` makes a field's writes visible to other threads. A `HashMap` is not safe for concurrent use without a lock.

**Files: what each call means.**

| Call | What it does | Durable after a power cut? |
|---|---|---|
| `BufferedOutputStream.write` | copies bytes into the stream's buffer in the JVM's memory | no |
| `OutputStream.flush()` | pushes buffered bytes to the next stream in the chain, and calls its `flush()`. At the bottom, a file's `write(2)`: into the kernel's page cache. The base `OutputStream.flush()` does nothing | no |
| `FileChannel.write` | `write(2)`: into the kernel's page cache | no |
| `FileChannel.force(true)` | `fsync(2)`: the file's contents (and metadata) reach the disk | yes, the contents |
| `close()` | releases the descriptor. It does not sync | no |
| `force` on a `FileChannel` opened on a directory | `fsync(2)` on the directory: creates, removes and renames in it become durable. Works on Linux and macOS, not on Windows | yes, the names |

**Small things.** `record Request(Record rec, CompletableFuture<Void> done) {}` declares an immutable class with those fields and accessors `rec()` and `done()`. `x -> …` is a lambda and `Consumer<String>` is "a function taking a String". `ByteBuffer` is big-endian by default. `String.format("%06d", n)` pads with zeros. Integers are signed: `Integer.toUnsignedLong` and `Short.toUnsignedInt` read them as unsigned; `(int) crc.getValue()` keeps the low 32 bits.

The official documentation is at https://docs.oracle.com/en/java/javase/21/docs/api/ (or `javadoc`-generated pages in your JDK).
