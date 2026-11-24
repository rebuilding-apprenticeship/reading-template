package walkv

import (
	"encoding/binary"
	"errors"
	"fmt"
	"hash/crc32"
)

// A record, in a log segment or a snapshot:
//
//	+---------+---------+---------------------------+
//	| len u32 | crc u32 | payload (len bytes)       |
//	+---------+---------+---------------------------+
//
// crc is the CRC-32 (IEEE) of the payload. The payload is
//
//	op u8 | keyLen u16 | key | value
//
// Integers are big-endian. Keys and values are stored as raw bytes.

const (
	opPut      byte = 1
	opDel      byte = 2
	headerSize      = 8
	minPayload      = 3
)

type record struct {
	op    byte
	key   string
	value []byte
}

var (
	// errTorn: the record runs past the end of the data. Only a crash mid-write does that.
	errTorn = errors.New("record runs past the end of the file")
	// errChecksum: the payload doesn't match its CRC.
	errChecksum = errors.New("checksum mismatch")
)

func encode(r record) []byte {
	n := minPayload + len(r.key) + len(r.value)
	buf := make([]byte, headerSize+n)
	p := buf[headerSize:]
	p[0] = r.op
	binary.BigEndian.PutUint16(p[1:3], uint16(len(r.key)))
	copy(p[3:], r.key)
	copy(p[3+len(r.key):], r.value)
	binary.BigEndian.PutUint32(buf[0:4], uint32(n))
	binary.BigEndian.PutUint32(buf[4:8], crc32.ChecksumIEEE(p))
	return buf
}

// decodeAt decodes the record that starts at data[off]. It returns the record and the
// offset just past it. When the length is readable but the record is damaged, next is
// still the offset just past it, so the caller can tell whether it was the last one.
func decodeAt(data []byte, off int) (rec record, next int, err error) {
	rest := len(data) - off
	if rest < headerSize {
		return record{}, len(data), errTorn
	}
	n := int(binary.BigEndian.Uint32(data[off:]))
	sum := binary.BigEndian.Uint32(data[off+4:])
	if n > rest-headerSize {
		return record{}, len(data), errTorn
	}
	next = off + headerSize + n
	p := data[off+headerSize : next]
	if crc32.ChecksumIEEE(p) != sum {
		return record{}, next, errChecksum
	}
	if n < minPayload {
		return record{}, next, fmt.Errorf("payload too short (%d bytes)", n)
	}
	keyLen := int(binary.BigEndian.Uint16(p[1:3]))
	if minPayload+keyLen > n || (p[0] != opPut && p[0] != opDel) {
		return record{}, next, fmt.Errorf("malformed payload")
	}
	rec = record{op: p[0], key: string(p[3 : 3+keyLen])}
	rec.value = append([]byte(nil), p[3+keyLen:]...)
	return rec, next, nil
}
