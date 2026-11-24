package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.stream.Stream;
import walkv.OsDisk;
import walkv.Store;
import walkv.sim.SimDisk;

/**
 * Runs the store in two ways:
 *
 * <pre>
 * java -cp out demo.Main demo    on a real temporary directory: writes, restart, compaction,
 *                                group commit, a corrupt record, a torn record
 * java -cp out demo.Main crash   on a pretend disk (walkv.sim): cuts the power at each probe
 *                                point and checks that every acknowledged write comes back
 * </pre>
 *
 * The output is the same on every run, and the same as the Go version's.
 */
public final class Main {
    public static void main(String[] args) throws Exception {
        String mode = args.length > 0 ? args[0] : "demo";
        switch (mode) {
            case "demo" -> demo();
            case "crash" -> crash();
            default -> {
                System.out.println("error: unknown mode \"" + mode + "\": use demo or crash");
                System.exit(1);
            }
        }
    }

    private static byte[] b(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String s(byte[] b) {
        return new String(b, StandardCharsets.UTF_8);
    }

    // --- demo: a real directory -------------------------------------------------------------

    private static Store open(Path dir, long compactAt) throws IOException {
        Store.Options o = new Store.Options();
        o.disk = new OsDisk(dir);
        o.compactAt = compactAt;
        o.log = note -> System.out.println("  recovery: " + note);
        return Store.open(o);
    }

    private static String files(Path dir) throws IOException {
        List<String> parts = new ArrayList<>();
        for (String name : new OsDisk(dir).list()) {
            parts.add(name + " (" + Files.size(dir.resolve(name)) + " bytes)");
        }
        return String.join(", ", parts);
    }

    private static void show(Store s) {
        for (String k : s.keys()) {
            System.out.println("  " + k + " = " + s(s.get(k)));
        }
    }

    private static void removeAll(Path dir) throws IOException {
        try (Stream<Path> walk = Files.walk(dir)) {
            for (Path p : walk.sorted(Comparator.reverseOrder()).toList()) {
                Files.delete(p);
            }
        }
    }

    private static void demo() throws Exception {
        Path dir = Files.createTempDirectory("walkv-demo-");
        Path dir3 = Files.createTempDirectory("walkv-demo-");
        Path dir4 = Files.createTempDirectory("walkv-demo-");
        try {
            demo(dir, dir3, dir4);
        } finally {
            removeAll(dir);
            removeAll(dir3);
            removeAll(dir4);
        }
    }

    private static void demo(Path dir, Path dir3, Path dir4) throws Exception {
        System.out.println("== 1. Writes, then a clean restart");
        Store s = open(dir, 0);
        String[][] users = {{"user:1", "ada"}, {"user:2", "brian"}, {"user:3", "chen"}};
        for (String[] kv : users) {
            System.out.println("put " + kv[0] + " = " + kv[1]);
            s.put(kv[0], b(kv[1]));
        }
        System.out.println("delete user:2");
        s.delete("user:2");
        s.close();
        System.out.println("reopen");
        s = open(dir, 0);
        System.out.println("  files: " + files(dir));
        show(s);
        s.close();

        System.out.println();
        System.out.println("== 2. Compaction at 512 bytes");
        s = open(dir, 512);
        for (int i = 1; i <= 40; i++) {
            s.put(String.format("order:%02d", i % 25), b("total=" + i * 100));
        }
        System.out.println("40 puts to 25 order keys");
        System.out.println("  files: " + files(dir));
        s.close();
        System.out.println("reopen");
        s = open(dir, 512);
        System.out.println("  " + s.keys().size() + " keys; order:15 = " + s(s.get("order:15")));
        s.close();

        System.out.println();
        System.out.println("== 3. Group commit: 8 concurrent writers, 25 puts each");
        Store s3 = open(dir3, 0);
        List<Thread> threads = new ArrayList<>();
        for (int g = 0; g < 8; g++) {
            final int gg = g;
            Thread t = new Thread(() -> {
                for (int i = 0; i < 25; i++) {
                    try {
                        s3.put(String.format("g%d:%02d", gg, i), b(Integer.toString(gg * 100 + i)));
                    } catch (IOException e) {
                        throw new RuntimeException(e);
                    }
                }
            });
            threads.add(t);
            t.start();
        }
        for (Thread t : threads) {
            t.join();
        }
        s3.close();
        s = open(dir3, 0);
        System.out.println("reopen: " + s.keys().size() + " keys back");
        s.close();

        System.out.println();
        System.out.println("== 4. A damaged record in the middle of the log");
        s = open(dir4, 0);
        for (int i = 1; i <= 5; i++) {
            s.put("item:" + i, b("value-" + "i".repeat(i)));
        }
        s.close();
        Path seg = dir4.resolve("wal-000001.log");
        byte[] good = Files.readAllBytes(seg);
        int off = 0;
        for (int i = 1; i < 3; i++) { // skip records 1 and 2
            off += 8 + 3 + "item:1".length() + "value-".length() + i;
        }
        byte[] bad = good.clone();
        bad[off + 8 + 3 + "item:3".length()] ^= 0x20; // a 'v' becomes 'V' in record 3's value
        Files.write(seg, bad);
        System.out.println("changed one byte of record 3 of 5 (it starts at offset " + off + ")");
        try {
            open(dir4, 0);
            System.out.println("reopen: opened (it should have failed)");
        } catch (IOException e) {
            System.out.println("reopen: open failed: " + e.getMessage());
        }

        System.out.println();
        System.out.println("== 5. A torn record at the end of the log");
        int last = 8 + 3 + "item:5".length() + "value-".length() + 5;
        Files.write(seg, Arrays.copyOf(good, good.length - last / 2));
        System.out.println("put the good bytes back, then cut the last record in half ("
                + (good.length - last / 2) + " of " + good.length + " bytes left)");
        s = open(dir4, 0);
        System.out.println("reopen: " + s.keys().size() + " keys: " + String.join(" ", s.keys()));
        s.put("item:6", b("after-the-tear"));
        s.close();
        s = open(dir4, 0);
        System.out.println("put item:6, reopen: " + s.keys().size() + " keys: " + String.join(" ", s.keys()));
        s.close();
    }

    // --- crash: the pretend disk ------------------------------------------------------------

    /** One write of the workload. value null means delete. */
    private record Write(int n, String key, String value) {}

    private static List<Write> workload() {
        List<Write> ws = new ArrayList<>();
        for (int i = 1; i <= 60; i++) {
            String key = String.format("user:%02d", (i * 7) % 20);
            ws.add(new Write(i, key, i % 9 != 0 ? String.format("v%02d-xxxxxxxxxx", i) : null));
        }
        return ws;
    }

    private record Picture(String point, Write pending, Map<String, String> acked, SimDisk disk, List<String> report) {}

    private static final Write NONE = new Write(0, null, null);

    private static void crash() throws Exception {
        final int compactAt = 512;
        SimDisk disk = new SimDisk();
        Map<String, String> acked = new HashMap<>();
        Write[] current = {NONE};
        int[] compactions = {0};
        List<Picture> pictures = new ArrayList<>();
        java.util.function.Consumer<String> take = point -> {
            SimDisk.Crashed c = disk.crash();
            pictures.add(new Picture(point, current[0], new HashMap<>(acked), c.disk(), c.report()));
        };

        Store.Options o = new Store.Options();
        o.disk = disk;
        o.compactAt = compactAt;
        o.probe = point -> {
            if (point.equals("compact:rotated")) {
                compactions[0]++;
            }
            // Pictures: the commit of write 10, and the first compaction.
            if ((point.startsWith("commit:") && current[0].n() == 10)
                    || (point.startsWith("compact:") && compactions[0] == 1)) {
                take.accept(point);
            }
        };
        Store s = Store.open(o);
        for (Write w : workload()) {
            current[0] = w;
            if (w.value() == null) {
                s.delete(w.key());
                acked.remove(w.key());
            } else {
                s.put(w.key(), b(w.value()));
                acked.put(w.key(), w.value());
            }
        }
        current[0] = NONE;
        take.accept("end");
        s.close();

        System.out.printf("== Crash simulation: %d writes to 20 keys, compaction at %d bytes (it ran %d times)%n",
                workload().size(), compactAt, compactions[0]);
        System.out.println("At each probe point of write 10 and of the first compaction, and after the last write,");
        System.out.println("the simulator kept a picture of what a power cut there would leave on disk.");
        System.out.println("Then it recovered the store from each picture and compared it with what was acknowledged.");
        List<String> lostAt = new ArrayList<>();
        for (Picture p : pictures) {
            System.out.println();
            if (p.pending().n() > 0) {
                System.out.println("-- power cut at " + p.point() + ", during write " + p.pending().n());
            } else {
                System.out.println("-- power cut at " + p.point() + ", after the last write");
            }
            for (String line : p.report()) {
                System.out.println("  disk: " + line);
            }
            Store.Options ro = new Store.Options();
            ro.disk = p.disk();
            ro.compactAt = compactAt;
            ro.log = note -> System.out.println("  recovery: " + note);
            Store r;
            try {
                r = Store.open(ro);
            } catch (IOException e) {
                System.out.println("  result: RECOVERY FAILED: " + e.getMessage());
                lostAt.add(p.point());
                continue;
            }
            List<String> lost = compare(r, p);
            r.close();
            if (lost.isEmpty()) {
                System.out.println("  result: ok, every acknowledged write is back (" + p.acked().size() + " keys)");
                continue;
            }
            lostAt.add(p.point());
            System.out.println("  result: LOST " + lost.size() + " acknowledged writes");
            for (int i = 0; i < lost.size(); i++) {
                if (i == 4) {
                    System.out.println("    ... and " + (lost.size() - 4) + " more");
                    break;
                }
                System.out.println("    " + lost.get(i));
            }
        }
        System.out.println();
        if (lostAt.isEmpty()) {
            System.out.println("SUMMARY: no acknowledged write lost at any of " + pictures.size() + " power cuts");
        } else {
            System.out.println("SUMMARY: acknowledged writes lost at " + lostAt.size() + " of " + pictures.size()
                    + " power cuts: " + String.join(", ", lostAt));
        }
    }

    /**
     * Every key whose recovered state is neither its acknowledged state nor the result of the
     * write that was in progress.
     */
    private static List<String> compare(Store r, Picture p) {
        TreeSet<String> keys = new TreeSet<>(p.acked().keySet());
        keys.addAll(r.keys());
        if (p.pending().key() != null) {
            keys.add(p.pending().key());
        }
        List<String> lost = new ArrayList<>();
        for (String k : keys) {
            String want = p.acked().get(k);
            byte[] gotBytes = r.get(k);
            String got = gotBytes == null ? null : s(gotBytes);
            if (java.util.Objects.equals(want, got)) {
                continue;
            }
            if (k.equals(p.pending().key()) && java.util.Objects.equals(got, p.pending().value())) {
                continue;
            }
            lost.add(k + ": acknowledged " + state(want) + ", recovered " + state(got));
        }
        return lost;
    }

    private static String state(String v) {
        return v == null ? "(absent)" : v;
    }
}
