// Package walkv is a key-value map kept in memory and made durable by a write-ahead log.
//
// The directory holds numbered files:
//
//	wal-000001.log, wal-000002.log, ...   log segments, oldest first
//	snap-000007.snap                      the whole map, as it was when wal-000007.log started
//
// A snapshot snap-N covers every segment numbered below N. Recovery loads the newest
// complete snapshot and replays the segments numbered N and up. Nothing is ever renamed:
// a half-written snapshot has no valid trailer, and recovery skips it.
//
// Every write goes through one goroutine, the committer. It takes all the writes waiting
// at that moment, appends them, and makes them durable with a single fsync (group commit).
// Put and Delete return only after the fsync that covers them.
package walkv

import (
	"bufio"
	"bytes"
	"encoding/binary"
	"errors"
	"fmt"
	"hash/crc32"
	"io"
	"sort"
	"strings"
	"sync"
)

const (
	maxBatch  = 256
	snapMagic = "SNP1"
)

var ErrClosed = errors.New("walkv: store is closed")

type Options struct {
	FS        FS
	CompactAt int64                         // compact when the active segment reaches this size; 0 means 64 KiB
	Probe     func(point string)            // called at each step of commit and compaction; nil in production
	Log       func(format string, a ...any) // notes from recovery; nil discards them
}

type request struct {
	rec  record
	done chan error
}

type Store struct {
	opts Options
	fs   FS

	mu   sync.RWMutex // guards data
	data map[string][]byte

	closeMu sync.RWMutex // guards closed, and sending on reqs
	closed  bool
	reqs    chan request
	stopped chan struct{} // closed when the committer has finished
	closeErr error

	// Owned by the committer goroutine once Open returns.
	seg     File
	segNum  int
	segSize int64
	broken  error // set when a write or fsync fails; every later write fails with it
}

func segName(n int) string  { return fmt.Sprintf("wal-%06d.log", n) }
func snapName(n int) string { return fmt.Sprintf("snap-%06d.snap", n) }

// number parses "wal-000012.log" with prefix "wal-" and suffix ".log" into 12.
func number(name, prefix, suffix string) (int, bool) {
	if !strings.HasPrefix(name, prefix) || !strings.HasSuffix(name, suffix) {
		return 0, false
	}
	var n int
	_, err := fmt.Sscanf(name[len(prefix):len(name)-len(suffix)], "%d", &n)
	return n, err == nil && n > 0
}

// Open recovers the store from opts.FS and starts the committer.
func Open(opts Options) (*Store, error) {
	if opts.CompactAt <= 0 {
		opts.CompactAt = 64 << 10
	}
	s := &Store{
		opts:    opts,
		fs:      opts.FS,
		data:    make(map[string][]byte),
		reqs:    make(chan request, maxBatch),
		stopped: make(chan struct{}),
	}
	if err := s.recover(); err != nil {
		return nil, err
	}
	go s.commitLoop()
	return s, nil
}

func (s *Store) logf(format string, a ...any) {
	if s.opts.Log != nil {
		s.opts.Log(format, a...)
	}
}

func (s *Store) probe(point string) {
	if s.opts.Probe != nil {
		s.opts.Probe(point)
	}
}

// --- recovery ------------------------------------------------------------------------

func (s *Store) recover() error {
	names, err := s.fs.List()
	if err != nil {
		return err
	}
	var segs, snaps []int
	for _, name := range names {
		if n, ok := number(name, "wal-", ".log"); ok {
			segs = append(segs, n)
		} else if n, ok := number(name, "snap-", ".snap"); ok {
			snaps = append(snaps, n)
		}
	}
	sort.Ints(segs)
	sort.Ints(snaps)

	// 1. Load the newest complete snapshot. An incomplete one is a compaction that died.
	base := 0
	for i := len(snaps) - 1; i >= 0 && base == 0; i-- {
		data, err := s.fs.ReadFile(snapName(snaps[i]))
		if err != nil {
			return err
		}
		entries, err := decodeSnapshot(data)
		if err != nil {
			s.logf("%s: incomplete snapshot (%v), ignoring it", snapName(snaps[i]), err)
			continue
		}
		for _, e := range entries {
			s.data[e.key] = e.value
		}
		base = snaps[i]
	}

	// 2. Replay the segments the snapshot doesn't cover, oldest first.
	var live []int
	for _, n := range segs {
		if n >= base {
			live = append(live, n)
		}
	}
	for i, n := range live {
		size, err := s.replay(n, i == len(live)-1)
		if err != nil {
			return err
		}
		s.segNum, s.segSize = n, size
	}

	// 3. Keep appending to the newest segment, or start the first one.
	if len(live) == 0 {
		s.segNum, s.segSize = max(base, 1), 0
		f, err := s.fs.Create(segName(s.segNum))
		if err != nil {
			return err
		}
		s.seg = f
		return s.fs.SyncDir()
	}
	s.seg, err = s.fs.OpenAppend(segName(s.segNum))
	return err
}

// replay applies one segment's records to the map and returns the size of its valid part.
// A damaged record at the very end of the newest segment is a torn write from a crash:
// it is cut off. A damaged record anywhere else is corruption, and recovery stops.
func (s *Store) replay(n int, newest bool) (int64, error) {
	name := segName(n)
	data, err := s.fs.ReadFile(name)
	if err != nil {
		return 0, err
	}
	off := 0
	for off < len(data) {
		rec, next, err := decodeAt(data, off)
		if err == nil {
			s.apply(rec)
			off = next
			continue
		}
		if !newest || next != len(data) {
			return 0, fmt.Errorf("%s: corrupt record at offset %d: %v", name, off, err)
		}
		s.logf("%s: dropping torn record at offset %d (%d bytes): %v", name, off, len(data)-off, err)
		f, err := s.fs.OpenAppend(name)
		if err != nil {
			return 0, err
		}
		defer f.Close()
		if err := f.Truncate(int64(off)); err != nil {
			return 0, err
		}
		if err := f.Sync(); err != nil {
			return 0, err
		}
		break
	}
	return int64(off), nil
}

func decodeSnapshot(data []byte) ([]record, error) {
	if len(data) < 12 {
		return nil, fmt.Errorf("%d bytes, too short", len(data))
	}
	body, trailer := data[:len(data)-12], data[len(data)-12:]
	if string(trailer[:4]) != snapMagic {
		return nil, errors.New("no trailer")
	}
	if crc32.ChecksumIEEE(body) != binary.BigEndian.Uint32(trailer[8:]) {
		return nil, errChecksum
	}
	var out []record
	for off := 0; off < len(body); {
		rec, next, err := decodeAt(body, off)
		if err != nil {
			return nil, err
		}
		out = append(out, rec)
		off = next
	}
	if len(out) != int(binary.BigEndian.Uint32(trailer[4:8])) {
		return nil, errors.New("entry count doesn't match the trailer")
	}
	return out, nil
}

// --- reads and writes ------------------------------------------------------------------

func (s *Store) Get(key string) ([]byte, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	v, ok := s.data[key]
	return bytes.Clone(v), ok
}

// Keys returns every key, sorted.
func (s *Store) Keys() []string {
	s.mu.RLock()
	defer s.mu.RUnlock()
	keys := make([]string, 0, len(s.data))
	for k := range s.data {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}

func (s *Store) Put(key string, value []byte) error {
	return s.submit(record{op: opPut, key: key, value: value})
}

func (s *Store) Delete(key string) error {
	return s.submit(record{op: opDel, key: key})
}

// submit hands a write to the committer and waits until it is durable.
func (s *Store) submit(rec record) error {
	req := request{rec: rec, done: make(chan error, 1)}
	s.closeMu.RLock()
	if s.closed {
		s.closeMu.RUnlock()
		return ErrClosed
	}
	s.reqs <- req
	s.closeMu.RUnlock()
	return <-req.done
}

func (s *Store) apply(rec record) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if rec.op == opPut {
		s.data[rec.key] = rec.value
	} else {
		delete(s.data, rec.key)
	}
}

// commitLoop is the committer. It runs until Close closes s.reqs.
func (s *Store) commitLoop() {
	defer close(s.stopped)
	for first := range s.reqs {
		batch := []request{first}
	collect:
		for len(batch) < maxBatch {
			select {
			case req, ok := <-s.reqs:
				if !ok {
					break collect
				}
				batch = append(batch, req)
			default:
				break collect
			}
		}
		err := s.commit(batch)
		if err == nil && s.segSize >= s.opts.CompactAt {
			if cerr := s.compact(); cerr != nil {
				s.logf("compaction failed, will retry: %v", cerr)
			}
		}
		for _, req := range batch {
			req.done <- err
		}
	}
	s.closeErr = s.seg.Close()
}

// commit appends a batch to the active segment and fsyncs it once.
func (s *Store) commit(batch []request) error {
	if s.broken != nil {
		return s.broken
	}
	w := bufio.NewWriter(s.seg)
	var n int64
	for _, req := range batch {
		b := encode(req.rec)
		w.Write(b) // a bufio.Writer remembers its first error; Flush returns it
		n += int64(len(b))
	}
	s.probe("commit:buffered")
	if err := w.Flush(); err != nil {
		s.broken = fmt.Errorf("walkv: writing %s: %w", segName(s.segNum), err)
		return s.broken
	}
	s.probe("commit:written")
	if err := s.seg.Sync(); err != nil {
		// After a failed fsync nobody knows what reached the disk. Stop taking writes.
		s.broken = fmt.Errorf("walkv: fsync %s: %w", segName(s.segNum), err)
		return s.broken
	}
	s.segSize += n
	s.probe("commit:synced")
	for _, req := range batch {
		s.apply(req.rec)
	}
	return nil
}

// --- compaction ------------------------------------------------------------------------

// compact starts a new segment, writes a snapshot of the map as of that moment, and then
// removes the segments and snapshots the new snapshot covers. It runs on the committer,
// so no write can change the map while it copies it.
func (s *Store) compact() error {
	next := s.segNum + 1
	f, err := s.fs.Create(segName(next))
	if err != nil {
		return err
	}
	if err := s.fs.SyncDir(); err != nil {
		f.Close()
		return err
	}
	old := s.seg
	s.seg, s.segNum, s.segSize = f, next, 0
	if err := old.Close(); err != nil {
		return err
	}
	s.probe("compact:rotated")

	s.mu.RLock()
	entries := make([]record, 0, len(s.data))
	for k, v := range s.data {
		entries = append(entries, record{op: opPut, key: k, value: v})
	}
	s.mu.RUnlock()
	sort.Slice(entries, func(i, j int) bool { return entries[i].key < entries[j].key })
	if err := s.writeSnapshot(next, entries); err != nil {
		return err
	}
	s.probe("compact:snapshot-written")

	names, err := s.fs.List()
	if err != nil {
		return err
	}
	for _, name := range names {
		n, isSeg := number(name, "wal-", ".log")
		if !isSeg {
			n, _ = number(name, "snap-", ".snap")
		}
		if n > 0 && n < next {
			if err := s.fs.Remove(name); err != nil {
				return err
			}
		}
	}
	if err := s.fs.SyncDir(); err != nil {
		return err
	}
	s.probe("compact:old-removed")
	return nil
}

// writeSnapshot writes snap-N: every entry as a put record, then a 12-byte trailer of
// magic, entry count and the CRC of everything before it.
func (s *Store) writeSnapshot(n int, entries []record) error {
	f, err := s.fs.Create(snapName(n))
	if err != nil {
		return err
	}
	defer f.Close()

	w := bufio.NewWriter(f)
	sum := crc32.NewIEEE()
	body := io.MultiWriter(w, sum)
	for _, e := range entries {
		if _, err := body.Write(encode(e)); err != nil {
			return err
		}
	}
	trailer := make([]byte, 12)
	copy(trailer, snapMagic)
	binary.BigEndian.PutUint32(trailer[4:], uint32(len(entries)))
	binary.BigEndian.PutUint32(trailer[8:], sum.Sum32())
	if _, err := w.Write(trailer); err != nil {
		return err
	}
	// Flush pushes the buffered snapshot out to the file, so it is safely on disk
	// before compact removes the segments it replaces.
	if err := w.Flush(); err != nil {
		return err
	}
	return s.fs.SyncDir()
}

// Close waits for queued writes, stops the committer and closes the active segment.
func (s *Store) Close() error {
	s.closeMu.Lock()
	if s.closed {
		s.closeMu.Unlock()
		return nil
	}
	s.closed = true
	close(s.reqs)
	s.closeMu.Unlock()
	<-s.stopped
	return s.closeErr
}
