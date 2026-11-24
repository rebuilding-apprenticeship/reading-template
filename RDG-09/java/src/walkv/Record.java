package walkv;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.CRC32;

/**
 * A record, in a log segment or a snapshot:
 *
 * <pre>
 * +---------+---------+---------------------------+
 * | len u32 | crc u32 | payload (len bytes)       |
 * +---------+---------+---------------------------+
 * </pre>
 *
 * crc is the CRC-32 (IEEE) of the payload. The payload is
 * {@code op u8 | keyLen u16 | key | value}. Integers are big-endian (ByteBuffer's default).
 * Keys and values are stored as raw bytes.
 */
final class Record {
    static final byte PUT = 1;
    static final byte DEL = 2;
    static final int HEADER_SIZE = 8;
    static final int MIN_PAYLOAD = 3;

    final byte op;
    final String key;
    final byte[] value;

    Record(byte op, String key, byte[] value) {
        this.op = op;
        this.key = key;
        this.value = value;
    }

    /** Thrown by {@link #decodeAt} for a damaged record. {@code next} is the offset just past it. */
    static final class Damaged extends Exception {
        private static final long serialVersionUID = 1L;
        final int next;
        final boolean torn;

        Damaged(String message, int next, boolean torn) {
            super(message);
            this.next = next;
            this.torn = torn;
        }
    }

    /** A decoded record and the offset of the one after it. */
    record Decoded(Record rec, int next) {}

    static int crc(byte[] b, int off, int len) {
        CRC32 c = new CRC32();
        c.update(b, off, len);
        return (int) c.getValue();
    }

    byte[] encode() {
        byte[] k = key.getBytes(StandardCharsets.UTF_8);
        int n = MIN_PAYLOAD + k.length + value.length;
        ByteBuffer buf = ByteBuffer.allocate(HEADER_SIZE + n);
        buf.position(HEADER_SIZE);
        buf.put(op).putShort((short) k.length).put(k).put(value);
        byte[] out = buf.array();
        buf.putInt(0, n);
        buf.putInt(4, crc(out, HEADER_SIZE, n));
        return out;
    }

    /**
     * Decodes the record that starts at data[off]. When the length is readable but the record
     * is damaged, the exception's {@code next} is the offset just past it, so the caller can
     * tell whether it was the last one.
     */
    static Decoded decodeAt(byte[] data, int off) throws Damaged {
        int rest = data.length - off;
        if (rest < HEADER_SIZE) {
            throw new Damaged("record runs past the end of the file", data.length, true);
        }
        ByteBuffer b = ByteBuffer.wrap(data);
        long n = Integer.toUnsignedLong(b.getInt(off));
        int sum = b.getInt(off + 4);
        if (n > rest - HEADER_SIZE) {
            throw new Damaged("record runs past the end of the file", data.length, true);
        }
        int p = off + HEADER_SIZE;
        int next = p + (int) n;
        if (crc(data, p, (int) n) != sum) {
            throw new Damaged("checksum mismatch", next, false);
        }
        if (n < MIN_PAYLOAD) {
            throw new Damaged("payload too short (" + n + " bytes)", next, false);
        }
        int keyLen = Short.toUnsignedInt(b.getShort(p + 1));
        byte op = data[p];
        if (MIN_PAYLOAD + keyLen > n || (op != PUT && op != DEL)) {
            throw new Damaged("malformed payload", next, false);
        }
        String key = new String(data, p + 3, keyLen, StandardCharsets.UTF_8);
        byte[] value = Arrays.copyOfRange(data, p + 3 + keyLen, next);
        return new Decoded(new Record(op, key, value), next);
    }
}
