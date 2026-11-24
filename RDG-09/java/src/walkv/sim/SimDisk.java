package walkv.sim;

import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.NoSuchFileException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import walkv.Disk;

/**
 * A pretend disk for crash tests. It implements {@link Disk} in memory and remembers what a real
 * disk would keep through a power cut:
 *
 * <ul>
 *   <li>a file's contents up to its last sync(), plus (to model a torn write) the first half of
 *       whatever was written after that;
 *   <li>the directory's names (creates and removes) as of its last syncDir().
 * </ul>
 *
 * close(), flush(), and anything a program buffers in its own memory change nothing on the disk.
 */
public final class SimDisk implements Disk {
    private static final class Node {
        byte[] data = new byte[0];
        int synced;
    }

    private Map<String, Node> files = new HashMap<>();   // the directory now
    private Map<String, Node> durable = new HashMap<>(); // the directory as of the last syncDir()

    /** What {@link #crash()} returns: the disk after the power cut, and one line per file. */
    public record Crashed(SimDisk disk, List<String> report) {}

    private final class SimFile extends DiskFile {
        private final Node n;
        private boolean closed;

        SimFile(Node n) {
            this.n = n;
        }

        @Override
        public void write(int b) throws IOException {
            write(new byte[] {(byte) b}, 0, 1);
        }

        @Override
        public void write(byte[] b, int off, int len) throws IOException {
            synchronized (SimDisk.this) {
                if (closed) {
                    throw new IOException("file already closed");
                }
                byte[] grown = Arrays.copyOf(n.data, n.data.length + len);
                System.arraycopy(b, off, grown, n.data.length, len);
                n.data = grown;
            }
        }

        @Override
        public void sync() {
            synchronized (SimDisk.this) {
                n.synced = n.data.length;
            }
        }

        @Override
        public void truncate(long size) {
            synchronized (SimDisk.this) {
                if (size < n.data.length) {
                    n.data = Arrays.copyOf(n.data, (int) size);
                }
                n.synced = Math.min(n.synced, n.data.length);
            }
        }

        @Override
        public void close() {
            synchronized (SimDisk.this) {
                closed = true;
            }
        }
    }

    @Override
    public synchronized DiskFile create(String name) throws IOException {
        if (files.containsKey(name)) {
            throw new FileAlreadyExistsException(name);
        }
        Node n = new Node();
        files.put(name, n);
        return new SimFile(n);
    }

    @Override
    public synchronized DiskFile openAppend(String name) throws IOException {
        Node n = files.get(name);
        if (n == null) {
            throw new NoSuchFileException(name);
        }
        return new SimFile(n);
    }

    @Override
    public synchronized byte[] readFile(String name) throws IOException {
        Node n = files.get(name);
        if (n == null) {
            throw new NoSuchFileException(name);
        }
        return n.data.clone();
    }

    @Override
    public synchronized void remove(String name) throws IOException {
        if (files.remove(name) == null) {
            throw new NoSuchFileException(name);
        }
    }

    @Override
    public synchronized List<String> list() {
        return files.keySet().stream().sorted().toList();
    }

    @Override
    public synchronized void syncDir() {
        durable = new HashMap<>(files);
    }

    /** The disk as a power cut at this instant would leave it, and how much of each file survived. */
    public synchronized Crashed crash() {
        SimDisk after = new SimDisk();
        List<String> report = new ArrayList<>();
        for (String name : durable.keySet().stream().sorted().toList()) {
            Node n = durable.get(name);
            int keep = n.synced + (n.data.length - n.synced) / 2;
            Node copy = new Node();
            copy.data = Arrays.copyOf(n.data, keep);
            copy.synced = keep;
            after.files.put(name, copy);
            String line = name + ": " + n.data.length + " bytes, " + n.synced + " synced";
            if (keep > n.synced) {
                line += ", " + (n.data.length - keep) + " unsynced bytes torn off";
            } else if (keep < n.data.length) {
                line += ", the rest lost";
            }
            report.add(line);
        }
        for (String name : files.keySet()) {
            if (!durable.containsKey(name)) {
                report.add(name + ": created but its directory entry was never synced, gone");
            }
        }
        for (String name : after.files.keySet()) {
            if (!files.containsKey(name)) {
                report.add(name + ": removed but the removal was never synced, back");
            }
        }
        report.sort(null);
        after.durable = new HashMap<>(after.files);
        return new Crashed(after, report);
    }
}
