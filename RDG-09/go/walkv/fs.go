package walkv

import (
	"io"
	"os"
	"path/filepath"
)

// FS is the part of a file system the store uses: one flat directory.
// OSFS is the real thing. Package sim has a pretend disk for crash tests.
type FS interface {
	Create(name string) (File, error)     // a new, empty file; fails if it exists
	OpenAppend(name string) (File, error) // an existing file; writes go to its end
	ReadFile(name string) ([]byte, error)
	Remove(name string) error
	List() ([]string, error) // every name in the directory, sorted
	SyncDir() error          // make the directory's creates and removes durable
}

// File is an open file. *os.File has all of these methods, so it is a File.
type File interface {
	io.Writer
	Truncate(size int64) error
	Sync() error // make the file's contents durable
	Close() error
}

// OSFS keeps the store's files in a real directory.
type OSFS struct{ Dir string }

func (o OSFS) path(name string) string { return filepath.Join(o.Dir, name) }

func (o OSFS) Create(name string) (File, error) {
	return os.OpenFile(o.path(name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
}

func (o OSFS) OpenAppend(name string) (File, error) {
	return os.OpenFile(o.path(name), os.O_WRONLY|os.O_APPEND, 0)
}

func (o OSFS) ReadFile(name string) ([]byte, error) { return os.ReadFile(o.path(name)) }

func (o OSFS) Remove(name string) error { return os.Remove(o.path(name)) }

func (o OSFS) List() ([]string, error) {
	entries, err := os.ReadDir(o.Dir) // sorted by name
	if err != nil {
		return nil, err
	}
	names := make([]string, 0, len(entries))
	for _, e := range entries {
		names = append(names, e.Name())
	}
	return names, nil
}

func (o OSFS) SyncDir() error {
	d, err := os.Open(o.Dir)
	if err != nil {
		return err
	}
	if err := d.Sync(); err != nil {
		d.Close()
		return err
	}
	return d.Close()
}
