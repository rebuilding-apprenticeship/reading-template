package walkv;

import java.io.IOException;
import java.io.OutputStream;
import java.util.List;

/**
 * The part of a file system the store uses: one flat directory. {@link OsDisk} is the real
 * thing. {@code walkv.sim.SimDisk} is a pretend disk for crash tests.
 */
public interface Disk {
    /** A new, empty file; fails if it exists. */
    DiskFile create(String name) throws IOException;

    /** An existing file; writes go to its end. */
    DiskFile openAppend(String name) throws IOException;

    byte[] readFile(String name) throws IOException;

    void remove(String name) throws IOException;

    /** Every name in the directory, sorted. */
    List<String> list() throws IOException;

    /** Make the directory's creates and removes durable. */
    void syncDir() throws IOException;

    /**
     * An open file. It is an OutputStream, so it can be wrapped in the usual java.io streams.
     * Its flush(), inherited from OutputStream, does nothing.
     */
    abstract class DiskFile extends OutputStream {
        /** Make the file's contents durable. */
        public abstract void sync() throws IOException;

        public abstract void truncate(long size) throws IOException;
    }
}
