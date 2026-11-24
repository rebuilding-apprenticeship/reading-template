// Command demo runs the store in two ways:
//
//	go run ./cmd/demo demo    on a real temporary directory: writes, restart, compaction,
//	                          group commit, a corrupt record, a torn record
//	go run ./cmd/demo crash   on a pretend disk (package sim): cuts the power at each probe
//	                          point and checks that every acknowledged write comes back
//
// The output is the same on every run, and the same as the Java version's.
package main

import (
	"fmt"
	"os"
	"strings"
	"sync"

	"walkv/sim"
	"walkv/walkv"
)

func main() {
	mode := "demo"
	if len(os.Args) > 1 {
		mode = os.Args[1]
	}
	var err error
	switch mode {
	case "demo":
		err = demo()
	case "crash":
		err = crash()
	default:
		err = fmt.Errorf("unknown mode %q: use demo or crash", mode)
	}
	if err != nil {
		fmt.Println("error:", err)
		os.Exit(1)
	}
}

func check(err error) {
	if err != nil {
		panic(err)
	}
}

// --- demo: a real directory -------------------------------------------------------------

func open(dir string, compactAt int64) (*walkv.Store, error) {
	return walkv.Open(walkv.Options{
		FS:        walkv.OSFS{Dir: dir},
		CompactAt: compactAt,
		Log:       func(format string, a ...any) { fmt.Printf("  recovery: "+format+"\n", a...) },
	})
}

func files(dir string) string {
	names, err := walkv.OSFS{Dir: dir}.List()
	check(err)
	var parts []string
	for _, name := range names {
		info, err := os.Stat(dir + "/" + name)
		check(err)
		parts = append(parts, fmt.Sprintf("%s (%d bytes)", name, info.Size()))
	}
	return strings.Join(parts, ", ")
}

func show(s *walkv.Store) {
	for _, k := range s.Keys() {
		v, _ := s.Get(k)
		fmt.Printf("  %s = %s\n", k, v)
	}
}

func demo() error {
	dir, err := os.MkdirTemp("", "walkv-demo-")
	check(err)
	defer os.RemoveAll(dir)

	fmt.Println("== 1. Writes, then a clean restart")
	s, err := open(dir, 0)
	check(err)
	for _, kv := range [][2]string{{"user:1", "ada"}, {"user:2", "brian"}, {"user:3", "chen"}} {
		fmt.Printf("put %s = %s\n", kv[0], kv[1])
		check(s.Put(kv[0], []byte(kv[1])))
	}
	fmt.Println("delete user:2")
	check(s.Delete("user:2"))
	check(s.Close())
	fmt.Println("reopen")
	s, err = open(dir, 0)
	check(err)
	fmt.Println("  files:", files(dir))
	show(s)
	check(s.Close())

	fmt.Println()
	fmt.Println("== 2. Compaction at 512 bytes")
	s, err = open(dir, 512)
	check(err)
	for i := 1; i <= 40; i++ {
		check(s.Put(fmt.Sprintf("order:%02d", i%25), []byte(fmt.Sprintf("total=%d", i*100))))
	}
	fmt.Println("40 puts to 25 order keys")
	fmt.Println("  files:", files(dir))
	check(s.Close())
	fmt.Println("reopen")
	s, err = open(dir, 512)
	check(err)
	v, _ := s.Get("order:15")
	fmt.Printf("  %d keys; order:15 = %s\n", len(s.Keys()), v)
	check(s.Close())

	fmt.Println()
	fmt.Println("== 3. Group commit: 8 concurrent writers, 25 puts each")
	dir3, err := os.MkdirTemp("", "walkv-demo-")
	check(err)
	defer os.RemoveAll(dir3)
	s, err = open(dir3, 0)
	check(err)
	var wg sync.WaitGroup
	for g := 0; g < 8; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			for i := 0; i < 25; i++ {
				check(s.Put(fmt.Sprintf("g%d:%02d", g, i), []byte(fmt.Sprintf("%d", g*100+i))))
			}
		}(g)
	}
	wg.Wait()
	check(s.Close())
	s, err = open(dir3, 0)
	check(err)
	fmt.Printf("reopen: %d keys back\n", len(s.Keys()))
	check(s.Close())

	fmt.Println()
	fmt.Println("== 4. A damaged record in the middle of the log")
	dir4, err := os.MkdirTemp("", "walkv-demo-")
	check(err)
	defer os.RemoveAll(dir4)
	s, err = open(dir4, 0)
	check(err)
	for i := 1; i <= 5; i++ {
		check(s.Put(fmt.Sprintf("item:%d", i), []byte("value-"+strings.Repeat("i", i))))
	}
	check(s.Close())
	seg := dir4 + "/wal-000001.log"
	good, err := os.ReadFile(seg)
	check(err)
	off := 0
	for i := 1; i < 3; i++ { // skip records 1 and 2
		off += 8 + 3 + len("item:1") + len("value-") + i
	}
	bad := append([]byte(nil), good...)
	bad[off+8+3+len("item:3")] ^= 0x20 // a 'v' becomes 'V' in record 3's value
	check(os.WriteFile(seg, bad, 0o644))
	fmt.Printf("changed one byte of record 3 of 5 (it starts at offset %d)\n", off)
	if _, err := open(dir4, 0); err != nil {
		fmt.Println("reopen: open failed:", err)
	} else {
		fmt.Println("reopen: opened (it should have failed)")
	}

	fmt.Println()
	fmt.Println("== 5. A torn record at the end of the log")
	last := 8 + 3 + len("item:5") + len("value-") + 5
	check(os.WriteFile(seg, good[:len(good)-last/2], 0o644))
	fmt.Printf("put the good bytes back, then cut the last record in half (%d of %d bytes left)\n", len(good)-last/2, len(good))
	s, err = open(dir4, 0)
	check(err)
	fmt.Printf("reopen: %d keys: %s\n", len(s.Keys()), strings.Join(s.Keys(), " "))
	check(s.Put("item:6", []byte("after-the-tear")))
	check(s.Close())
	s, err = open(dir4, 0)
	check(err)
	fmt.Printf("put item:6, reopen: %d keys: %s\n", len(s.Keys()), strings.Join(s.Keys(), " "))
	return s.Close()
}

// --- crash: the pretend disk ------------------------------------------------------------

type write struct {
	n     int
	key   string
	value string // "" means delete
}

func workload() []write {
	var ws []write
	for i := 1; i <= 60; i++ {
		w := write{n: i, key: fmt.Sprintf("user:%02d", (i*7)%20)}
		if i%9 != 0 {
			w.value = fmt.Sprintf("v%02d-xxxxxxxxxx", i)
		}
		ws = append(ws, w)
	}
	return ws
}

type picture struct {
	point   string
	during  int               // the write in progress when the power went
	pending write             // that write: it may or may not survive
	acked   map[string]string // every acknowledged key and its value
	disk    *sim.Disk
	report  []string
}

func crash() error {
	const compactAt = 512
	disk := sim.NewDisk()
	acked := map[string]string{}
	var current write
	pictures := map[string]*picture{}
	var order []string
	take := func(point string) {
		after, report := disk.Crash()
		p := &picture{point: point, during: current.n, pending: current, disk: after, report: report, acked: map[string]string{}}
		for k, v := range acked {
			p.acked[k] = v
		}
		order = append(order, point)
		pictures[point] = p
	}

	compactions := 0
	s, err := walkv.Open(walkv.Options{FS: disk, CompactAt: compactAt, Probe: func(point string) {
		if point == "compact:rotated" {
			compactions++
		}
		// Pictures: the commit of write 10, and the first compaction.
		if (strings.HasPrefix(point, "commit:") && current.n == 10) || (strings.HasPrefix(point, "compact:") && compactions == 1) {
			take(point)
		}
	}})
	check(err)
	for _, w := range workload() {
		current = w
		if w.value == "" {
			check(s.Delete(w.key))
			delete(acked, w.key)
		} else {
			check(s.Put(w.key, []byte(w.value)))
			acked[w.key] = w.value
		}
	}
	current = write{}
	take("end")
	check(s.Close())

	fmt.Printf("== Crash simulation: %d writes to 20 keys, compaction at %d bytes (it ran %d times)\n", len(workload()), compactAt, compactions)
	fmt.Println("At each probe point of write 10 and of the first compaction, and after the last write,")
	fmt.Println("the simulator kept a picture of what a power cut there would leave on disk.")
	fmt.Println("Then it recovered the store from each picture and compared it with what was acknowledged.")
	var lostAt []string
	for _, point := range order {
		p := pictures[point]
		fmt.Println()
		if p.during > 0 {
			fmt.Printf("-- power cut at %s, during write %d\n", point, p.during)
		} else {
			fmt.Printf("-- power cut at %s, after the last write\n", point)
		}
		for _, line := range p.report {
			fmt.Println("  disk:", line)
		}
		var notes []string
		r, err := walkv.Open(walkv.Options{FS: p.disk, CompactAt: compactAt,
			Log: func(format string, a ...any) { notes = append(notes, fmt.Sprintf(format, a...)) }})
		for _, n := range notes {
			fmt.Println("  recovery:", n)
		}
		if err != nil {
			fmt.Println("  result: RECOVERY FAILED:", err)
			lostAt = append(lostAt, point)
			continue
		}
		lost := compare(r, p)
		r.Close()
		if len(lost) == 0 {
			fmt.Printf("  result: ok, every acknowledged write is back (%d keys)\n", len(p.acked))
			continue
		}
		lostAt = append(lostAt, point)
		fmt.Printf("  result: LOST %d acknowledged writes\n", len(lost))
		for i, l := range lost {
			if i == 4 {
				fmt.Printf("    ... and %d more\n", len(lost)-4)
				break
			}
			fmt.Println("   ", l)
		}
	}
	fmt.Println()
	if len(lostAt) == 0 {
		fmt.Printf("SUMMARY: no acknowledged write lost at any of %d power cuts\n", len(order))
	} else {
		fmt.Printf("SUMMARY: acknowledged writes lost at %d of %d power cuts: %s\n", len(lostAt), len(order), strings.Join(lostAt, ", "))
	}
	return nil
}

// compare lists every key whose recovered state is neither its acknowledged state nor
// the result of the write that was in progress.
func compare(r *walkv.Store, p *picture) []string {
	keys := map[string]bool{p.pending.key: p.pending.key != ""}
	for k := range p.acked {
		keys[k] = true
	}
	for _, k := range r.Keys() {
		keys[k] = true
	}
	var lost []string
	for _, k := range sortedKeys(keys) {
		want, wanted := p.acked[k]
		got, have := r.Get(k)
		if have == wanted && string(got) == want {
			continue
		}
		if k == p.pending.key && have == (p.pending.value != "") && string(got) == p.pending.value {
			continue
		}
		lost = append(lost, fmt.Sprintf("%s: acknowledged %s, recovered %s", k, state(want, wanted), state(string(got), have)))
	}
	return lost
}

func state(v string, ok bool) string {
	if !ok {
		return "(absent)"
	}
	return v
}

func sortedKeys(m map[string]bool) []string {
	var ks []string
	for k, ok := range m {
		if ok {
			ks = append(ks, k)
		}
	}
	for i := 1; i < len(ks); i++ {
		for j := i; j > 0 && ks[j] < ks[j-1]; j-- {
			ks[j], ks[j-1] = ks[j-1], ks[j]
		}
	}
	return ks
}
