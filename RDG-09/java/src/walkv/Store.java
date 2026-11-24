package walkv;

import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.Consumer;
import java.util.zip.CRC32;
import java.util.zip.CheckedOutputStream;

/**
 * A key-value map kept in memory and made durable by a write-ahead log.
 *
 * <p>The directory holds numbered files:
 *
 * <pre>
 * wal-000001.log, wal-000002.log, ...   log segments, oldest first
 * snap-000007.snap                      the whole map, as it was when wal-000007.log started
 * </pre>
 *
 * A snapshot snap-N covers every segment numbered below N. Recovery loads the newest complete
 * snapshot and replays the segments numbered N and up. Nothing is ever renamed: a half-written
 * snapshot has no valid trailer, and recovery skips it.
 *
 * <p>Every write goes through one thread, the committer. It takes all the writes waiting at that
 * moment, appends them, and makes them durable with a single fsync (group commit). put and
 * delete return only after the fsync that covers them.
 */
public final class Store implements AutoCloseable {
    private static final int MAX_BATCH = 256;
    private static final byte[] SNAP_MAGIC = "SNP1".getBytes(StandardCharsets.US_ASCII);

    public static final class Options {
        public Disk disk;
        public long compactAt;           // compact when the active segment reaches this size; 0 means 64 KiB
        public Consumer<String> probe;   // called at each step of commit and compaction; null in production
        public Consumer<String> log;     // notes from recovery; null discards them
    }

    private record Request(Record rec, CompletableFuture<Void> done) {}

    private static final Request STOP = new Request(null, null);

    private final Options opts;
    private final Disk disk;

    private final ReadWriteLock lock = new ReentrantReadWriteLock(); // guards data
    private final Map<String, byte[]> data = new HashMap<>();

    private final ReadWriteLock closeLock = new ReentrantReadWriteLock(); // guards closed, and adding to queue
    private boolean closed;
    private final LinkedBlockingQueue<Request> queue = new LinkedBlockingQueue<>();
    private final Thread committer;
    private volatile IOException closeError;

    // Owned by the committer thread once open() returns.
    private Disk.DiskFile seg;
    private int segNum;
    private long segSize;
    private IOException broken; // set when a write or fsync fails; every later write fails with it

    static String segName(int n) {
        return String.format("wal-%06d.log", n);
    }

    static String snapName(int n) {
        return String.format("snap-%06d.snap", n);
    }

    /** Parses "wal-000012.log" with prefix "wal-" and suffix ".log" into 12, or 0. */
    static int number(String name, String prefix, String suffix) {
        if (!name.startsWith(prefix) || !name.endsWith(suffix)) {
            return 0;
        }
        try {
            return Math.max(0, Integer.parseInt(name.substring(prefix.length(), name.length() - suffix.length())));
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    private Store(Options opts) {
        this.opts = opts;
        this.disk = opts.disk;
        if (opts.compactAt <= 0) {
            opts.compactAt = 64 << 10;
        }
        this.committer = new Thread(this::commitLoop, "walkv-committer");
    }

    /** Recovers the store from opts.disk and starts the committer. */
    public static Store open(Options opts) throws IOException {
        Store s = new Store(opts);
        s.recover();
        s.committer.start();
        return s;
    }

    private void log(String message) {
        if (opts.log != null) {
            opts.log.accept(message);
        }
    }

    private void probe(String point) {
        if (opts.probe != null) {
            opts.probe.accept(point);
        }
    }

    // --- recovery ------------------------------------------------------------------------

    private void recover() throws IOException {
        List<Integer> segs = new ArrayList<>();
        List<Integer> snaps = new ArrayList<>();
        for (String name : disk.list()) {
            int n = number(name, "wal-", ".log");
            if (n > 0) {
                segs.add(n);
            } else if ((n = number(name, "snap-", ".snap")) > 0) {
                snaps.add(n);
            }
        }
        segs.sort(null);
        snaps.sort(null);

        // 1. Load the newest complete snapshot. An incomplete one is a compaction that died.
        int base = 0;
        for (int i = snaps.size() - 1; i >= 0 && base == 0; i--) {
            String name = snapName(snaps.get(i));
            List<Record> entries;
            try {
                entries = decodeSnapshot(disk.readFile(name));
            } catch (Record.Damaged e) {
                log(name + ": incomplete snapshot (" + e.getMessage() + "), ignoring it");
                continue;
            }
            for (Record e : entries) {
                data.put(e.key, e.value);
            }
            base = snaps.get(i);
        }

        // 2. Replay the segments the snapshot doesn't cover, oldest first.
        List<Integer> live = new ArrayList<>();
        for (int n : segs) {
            if (n >= base) {
                live.add(n);
            }
        }
        for (int i = 0; i < live.size(); i++) {
            long size = replay(live.get(i), i == live.size() - 1);
            segNum = live.get(i);
            segSize = size;
        }

        // 3. Keep appending to the newest segment, or start the first one.
        if (live.isEmpty()) {
            segNum = Math.max(base, 1);
            segSize = 0;
            seg = disk.create(segName(segNum));
            disk.syncDir();
            return;
        }
        seg = disk.openAppend(segName(segNum));
    }

    /**
     * Applies one segment's records to the map and returns the size of its valid part. A damaged
     * record at the very end of the newest segment is a torn write from a crash: it is cut off.
     * A damaged record anywhere else is corruption, and recovery stops.
     */
    private long replay(int n, boolean newest) throws IOException {
        String name = segName(n);
        byte[] bytes = disk.readFile(name);
        int off = 0;
        while (off < bytes.length) {
            try {
                Record.Decoded d = Record.decodeAt(bytes, off);
                apply(d.rec());
                off = d.next();
                continue;
            } catch (Record.Damaged e) {
                if (!newest || e.next != bytes.length) {
                    throw new IOException(name + ": corrupt record at offset " + off + ": " + e.getMessage());
                }
                log(name + ": dropping torn record at offset " + off + " (" + (bytes.length - off) + " bytes): " + e.getMessage());
            }
            try (Disk.DiskFile f = disk.openAppend(name)) {
                f.truncate(off);
                f.sync();
            }
            break;
        }
        return off;
    }

    static List<Record> decodeSnapshot(byte[] bytes) throws Record.Damaged {
        if (bytes.length < 12) {
            throw new Record.Damaged(bytes.length + " bytes, too short", 0, false);
        }
        int bodyLen = bytes.length - 12;
        ByteBuffer trailer = ByteBuffer.wrap(bytes, bodyLen, 12);
        for (int i = 0; i < 4; i++) {
            if (bytes[bodyLen + i] != SNAP_MAGIC[i]) {
                throw new Record.Damaged("no trailer", 0, false);
            }
        }
        if (Record.crc(bytes, 0, bodyLen) != trailer.getInt(bodyLen + 8)) {
            throw new Record.Damaged("checksum mismatch", 0, false);
        }
        byte[] body = java.util.Arrays.copyOf(bytes, bodyLen);
        List<Record> out = new ArrayList<>();
        for (int off = 0; off < body.length; ) {
            Record.Decoded d = Record.decodeAt(body, off);
            out.add(d.rec());
            off = d.next();
        }
        if (out.size() != trailer.getInt(bodyLen + 4)) {
            throw new Record.Damaged("entry count doesn't match the trailer", 0, false);
        }
        return out;
    }

    // --- reads and writes ------------------------------------------------------------------

    public byte[] get(String key) {
        lock.readLock().lock();
        try {
            byte[] v = data.get(key);
            return v == null ? null : v.clone();
        } finally {
            lock.readLock().unlock();
        }
    }

    /** Every key, sorted. */
    public List<String> keys() {
        lock.readLock().lock();
        try {
            return data.keySet().stream().sorted().toList();
        } finally {
            lock.readLock().unlock();
        }
    }

    public void put(String key, byte[] value) throws IOException {
        submit(new Record(Record.PUT, key, value));
    }

    public void delete(String key) throws IOException {
        submit(new Record(Record.DEL, key, new byte[0]));
    }

    /** Hands a write to the committer and waits until it is durable. */
    private void submit(Record rec) throws IOException {
        Request req = new Request(rec, new CompletableFuture<>());
        closeLock.readLock().lock();
        try {
            if (closed) {
                throw new IOException("walkv: store is closed");
            }
            queue.add(req);
        } finally {
            closeLock.readLock().unlock();
        }
        try {
            req.done().get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new InterruptedIOException("interrupted waiting for the commit");
        } catch (ExecutionException e) {
            throw (IOException) e.getCause();
        }
    }

    private void apply(Record rec) {
        lock.writeLock().lock();
        try {
            if (rec.op == Record.PUT) {
                data.put(rec.key, rec.value);
            } else {
                data.remove(rec.key);
            }
        } finally {
            lock.writeLock().unlock();
        }
    }

    /** The committer. It runs until close() queues STOP. */
    private void commitLoop() {
        boolean stopping = false;
        while (!stopping) {
            List<Request> batch = new ArrayList<>();
            try {
                Request first = queue.take();
                if (first == STOP) {
                    break;
                }
                batch.add(first);
            } catch (InterruptedException e) {
                break;
            }
            while (batch.size() < MAX_BATCH) {
                Request req = queue.poll();
                if (req == null) {
                    break;
                }
                if (req == STOP) {
                    stopping = true;
                    break;
                }
                batch.add(req);
            }
            IOException err = null;
            try {
                commit(batch);
                if (segSize >= opts.compactAt) {
                    try {
                        compact();
                    } catch (IOException e) {
                        log("compaction failed, will retry: " + e.getMessage());
                    }
                }
            } catch (IOException e) {
                err = e;
            }
            for (Request req : batch) {
                if (err == null) {
                    req.done().complete(null);
                } else {
                    req.done().completeExceptionally(err);
                }
            }
        }
        try {
            seg.close();
        } catch (IOException e) {
            closeError = e;
        }
    }

    /** Appends a batch to the active segment and fsyncs it once. */
    private void commit(List<Request> batch) throws IOException {
        if (broken != null) {
            throw broken;
        }
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        for (Request req : batch) {
            buf.write(req.rec().encode());
        }
        probe("commit:buffered");
        try {
            seg.write(buf.toByteArray());
        } catch (IOException e) {
            broken = new IOException("walkv: writing " + segName(segNum), e);
            throw broken;
        }
        probe("commit:written");
        try {
            seg.sync();
        } catch (IOException e) {
            // After a failed fsync nobody knows what reached the disk. Stop taking writes.
            broken = new IOException("walkv: fsync " + segName(segNum), e);
            throw broken;
        }
        segSize += buf.size();
        probe("commit:synced");
        for (Request req : batch) {
            apply(req.rec());
        }
    }

    // --- compaction ------------------------------------------------------------------------

    /**
     * Starts a new segment, writes a snapshot of the map as of that moment, and then removes the
     * segments and snapshots the new snapshot covers. It runs on the committer, so no write can
     * change the map while it copies it.
     */
    private void compact() throws IOException {
        int next = segNum + 1;
        Disk.DiskFile f = disk.create(segName(next));
        try {
            disk.syncDir();
        } catch (IOException e) {
            f.close();
            throw e;
        }
        Disk.DiskFile old = seg;
        seg = f;
        segNum = next;
        segSize = 0;
        old.close();
        probe("compact:rotated");

        List<Record> entries = new ArrayList<>();
        lock.readLock().lock();
        try {
            for (Map.Entry<String, byte[]> e : data.entrySet()) {
                entries.add(new Record(Record.PUT, e.getKey(), e.getValue()));
            }
        } finally {
            lock.readLock().unlock();
        }
        entries.sort((a, b) -> a.key.compareTo(b.key));
        writeSnapshot(next, entries);
        probe("compact:snapshot-written");

        for (String name : disk.list()) {
            int n = number(name, "wal-", ".log");
            if (n == 0) {
                n = number(name, "snap-", ".snap");
            }
            if (n > 0 && n < next) {
                disk.remove(name);
            }
        }
        disk.syncDir();
        probe("compact:old-removed");
    }

    /**
     * Writes snap-N: every entry as a put record, then a 12-byte trailer of magic, entry count and
     * the CRC of everything before it.
     */
    private void writeSnapshot(int n, List<Record> entries) throws IOException {
        CRC32 sum = new CRC32();
        try (Disk.DiskFile f = disk.create(snapName(n));
                BufferedOutputStream buf = new BufferedOutputStream(f)) {
            CheckedOutputStream body = new CheckedOutputStream(buf, sum);
            for (Record e : entries) {
                body.write(e.encode());
            }
            DataOutputStream trailer = new DataOutputStream(buf);
            trailer.write(SNAP_MAGIC);
            trailer.writeInt(entries.size());
            trailer.writeInt((int) sum.getValue());
            // flush() pushes the buffered snapshot out to the file, so it is safely on disk
            // before compact() removes the segments it replaces.
            buf.flush();
        }
        disk.syncDir();
    }

    /** Waits for queued writes, stops the committer and closes the active segment. */
    @Override
    public void close() throws IOException {
        closeLock.writeLock().lock();
        try {
            if (closed) {
                return;
            }
            closed = true;
            queue.add(STOP);
        } finally {
            closeLock.writeLock().unlock();
        }
        try {
            committer.join();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new InterruptedIOException("interrupted waiting for the committer");
        }
        if (closeError != null) {
            throw closeError;
        }
    }
}
