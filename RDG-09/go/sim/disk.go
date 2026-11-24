// Package sim is a pretend disk for crash tests. It implements walkv.FS in memory and
// remembers what a real disk would keep through a power cut:
//
//   - a file's contents up to its last Sync, plus (to model a torn write) the first half
//     of whatever was written after that;
//   - the directory's names (creates and removes) as of its last SyncDir.
//
// Close, and anything a program buffers in its own memory, change nothing on the disk.
package sim

import (
	"fmt"
	"io/fs"
	"sort"
	"sync"

	"walkv/walkv"
)

type node struct {
	data   []byte
	synced int
}

type Disk struct {
	mu      sync.Mutex
	files   map[string]*node // the directory now
	durable map[string]*node // the directory as of the last SyncDir
}

func NewDisk() *Disk {
	return &Disk{files: map[string]*node{}, durable: map[string]*node{}}
}

type file struct {
	d      *Disk
	n      *node
	closed bool
}

func (f *file) Write(p []byte) (int, error) {
	f.d.mu.Lock()
	defer f.d.mu.Unlock()
	if f.closed {
		return 0, fs.ErrClosed
	}
	f.n.data = append(f.n.data, p...)
	return len(p), nil
}

func (f *file) Truncate(size int64) error {
	f.d.mu.Lock()
	defer f.d.mu.Unlock()
	if int(size) < len(f.n.data) {
		f.n.data = f.n.data[:size]
	}
	f.n.synced = min(f.n.synced, len(f.n.data))
	return nil
}

func (f *file) Sync() error {
	f.d.mu.Lock()
	defer f.d.mu.Unlock()
	f.n.synced = len(f.n.data)
	return nil
}

func (f *file) Close() error {
	f.d.mu.Lock()
	defer f.d.mu.Unlock()
	f.closed = true
	return nil
}

func (d *Disk) Create(name string) (walkv.File, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	if _, ok := d.files[name]; ok {
		return nil, fmt.Errorf("create %s: %w", name, fs.ErrExist)
	}
	n := &node{}
	d.files[name] = n
	return &file{d: d, n: n}, nil
}

func (d *Disk) OpenAppend(name string) (walkv.File, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	n, ok := d.files[name]
	if !ok {
		return nil, fmt.Errorf("open %s: %w", name, fs.ErrNotExist)
	}
	return &file{d: d, n: n}, nil
}

func (d *Disk) ReadFile(name string) ([]byte, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	n, ok := d.files[name]
	if !ok {
		return nil, fmt.Errorf("read %s: %w", name, fs.ErrNotExist)
	}
	return append([]byte(nil), n.data...), nil
}

func (d *Disk) Remove(name string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	if _, ok := d.files[name]; !ok {
		return fmt.Errorf("remove %s: %w", name, fs.ErrNotExist)
	}
	delete(d.files, name)
	return nil
}

func (d *Disk) List() ([]string, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	return sortedNames(d.files), nil
}

func (d *Disk) SyncDir() error {
	d.mu.Lock()
	defer d.mu.Unlock()
	d.durable = make(map[string]*node, len(d.files))
	for name, n := range d.files {
		d.durable[name] = n
	}
	return nil
}

// Crash returns the disk as a power cut at this instant would leave it, and one line per
// surviving file saying how much of it survived.
func (d *Disk) Crash() (*Disk, []string) {
	d.mu.Lock()
	defer d.mu.Unlock()
	after := NewDisk()
	var report []string
	for _, name := range sortedNames(d.durable) {
		n := d.durable[name]
		keep := n.synced + (len(n.data)-n.synced)/2
		after.files[name] = &node{data: append([]byte(nil), n.data[:keep]...), synced: keep}
		line := fmt.Sprintf("%s: %d bytes, %d synced", name, len(n.data), n.synced)
		if keep > n.synced {
			line += fmt.Sprintf(", %d unsynced bytes torn off", len(n.data)-keep)
		} else if keep < len(n.data) {
			line += ", the rest lost"
		}
		report = append(report, line)
	}
	for name := range d.files {
		if _, ok := d.durable[name]; !ok {
			report = append(report, name+": created but its directory entry was never synced, gone")
		}
	}
	for name := range after.files {
		if _, ok := d.files[name]; !ok {
			report = append(report, name+": removed but the removal was never synced, back")
		}
	}
	sort.Strings(report)
	after.durable = make(map[string]*node, len(after.files))
	for name, n := range after.files {
		after.durable[name] = n
	}
	return after, report
}

// Size is the current length of a file, or -1.
func (d *Disk) Size(name string) int {
	d.mu.Lock()
	defer d.mu.Unlock()
	if n, ok := d.files[name]; ok {
		return len(n.data)
	}
	return -1
}

func sortedNames(m map[string]*node) []string {
	names := make([]string, 0, len(m))
	for name := range m {
		names = append(names, name)
	}
	sort.Strings(names)
	return names
}

var _ walkv.FS = (*Disk)(nil)
