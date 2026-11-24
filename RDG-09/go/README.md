# walkv (Go)

A key-value store made durable by a write-ahead log: length-prefixed, CRC32-checked records; replay that drops a torn tail and stops on corruption in the middle; compaction into a snapshot and a new segment. The same job as your FND-04 `kvd` storage, written by someone else, in Go. Standard library only.

| File | What it does |
|---|---|
| `walkv/record.go` | the record format: `encode`, `decodeAt` |
| `walkv/fs.go` | the file-system interface the store uses, and `OSFS`, the real one |
| `walkv/store.go` | the store: recovery, `Put`/`Delete`/`Get`, the committer goroutine, compaction. **Most of your reading is here.** |
| `sim/disk.go` | a pretend disk for crash tests: it remembers what was synced. Read its top comment; the rest is support |
| `cmd/demo/main.go` | the demo program: `demo` on a real directory, `crash` on the pretend disk |
| `expected-output/demo.txt`, `crash.txt` | what the two modes print, captured, in case you can't run Go |

Run: `python run.py run RDG-09 demo` (or `crash`). Your codespace has Go 1.22+; on your own machine, install it, or read `expected-output/`. The output is the same every run.

**Run `demo` whenever you like. Run `crash` (or open `expected-output/crash.txt`) only after you've written up the durability bug.** It's there to confirm what you found by reading.

## Reading guide: the Go you'll meet

Not a tutorial. Just what this code relies on.

**Errors are values.** A function that can fail returns `error` as its last result, and the caller checks it: `if err := f.Sync(); err != nil { return err }`. There are no exceptions to catch. An error that nobody assigns or checks is gone, silently: `w.Write(b)` on a line by itself throws its error away. `fmt.Errorf("...: %w", err)` wraps an error in a message; `errors.Is` looks through the wrapping. `panic` exists but is for bugs, not I/O failures.

**`defer`** runs a call when the surrounding *function* returns, not when the block ends. `defer f.Close()` closes the file on every return path, and discards whatever `Close` returns. Deferred calls run last-in first-out.

**Multiple results and `:=`.** `n, ok := number(...)` declares and assigns. Inside an `if` or `for` header, `:=` declares new variables that exist only there, and may shadow outer ones with the same name.

**Interfaces are satisfied implicitly.** `*os.File` has `Write`, `Truncate`, `Sync` and `Close`, so it *is* a `walkv.File`; nothing declares it. `var _ walkv.FS = (*Disk)(nil)` is a compile-time check that a type satisfies an interface.

**Concurrency.** A goroutine (`go f()`) is a lightweight thread. A channel (`chan T`) passes values between goroutines: `ch <- v` sends, `v := <-ch` receives, both block until the other side is ready (or the buffer, `make(chan T, n)`, has room). `for v := range ch` receives until the channel is closed. `close(ch)` wakes every receiver; sending on a closed channel panics. A `select` with a `default` case never blocks. A labelled `break collect` leaves the loop named `collect`, not just the `select`. `sync.RWMutex`: many readers (`RLock`) or one writer (`Lock`). Maps are not safe for concurrent use without a lock.

**Files: what each call means.**

| Call | What it does | Durable after a power cut? |
|---|---|---|
| `bufio.Writer.Write` | copies bytes into the writer's buffer in *your process's* memory | no |
| `bufio.Writer.Flush` | writes the buffer to the underlying `io.Writer` (here, the file): a `write(2)` into the kernel's page cache | no |
| `(*os.File).Write` | `write(2)`: into the kernel's page cache | no |
| `(*os.File).Sync` | `fsync(2)` (on macOS, `F_FULLFSYNC`): the file's contents reach the disk | yes, the contents |
| `(*os.File).Close` | releases the descriptor. It does not sync | no |
| `Sync` on a directory opened with `os.Open` | `fsync(2)` on the directory: creates, removes and renames in it become durable | yes, the names |

A `bufio.Writer` remembers the first error it hits; every later `Write` returns it, and so does `Flush`. That's why some code ignores `Write`'s result and checks `Flush`'s.

**Small things.** `[]byte` is a slice: a view of an array, so two slices can share memory; `bytes.Clone` and `append([]byte(nil), b...)` copy. `string(b)` copies. `binary.BigEndian.Uint32(b)` reads four bytes as a big-endian integer. `io.MultiWriter(a, b)` writes everything to both. `fmt.Sscanf(s, "%d", &n)` parses a number. `min`/`max` are built in (Go 1.21+).

The official documentation is at https://pkg.go.dev/std (`go doc bufio.Writer.Flush` works offline).
