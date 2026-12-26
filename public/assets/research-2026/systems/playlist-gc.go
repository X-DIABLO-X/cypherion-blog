package main

import (
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"runtime/metrics"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	segments = 90
	requests = 30_000
	workers  = 4
)

func makePlaylist() string {
	var text strings.Builder
	text.WriteString("#EXTM3U\n#EXT-X-TARGETDURATION:6\n")
	for i := 0; i < segments; i++ {
		fmt.Fprintf(&text, "#EXTINF:6.000,\nsegment-%05d.m4s\n", i)
	}
	return text.String()
}

type segment struct {
	duration string
	name     string
}

func rewritePlaylist(source, suffix string) []segment {
	lines := strings.Split(source, "\n")
	rewritten := make([]segment, 0)
	for i := 0; i+1 < len(lines); i++ {
		duration, media := strings.CutPrefix(lines[i], "#EXTINF:")
		if media {
			rewritten = append(rewritten, segment{strings.TrimSuffix(duration, ","), lines[i+1] + suffix})
		}
	}
	return rewritten
}

func readRuntimeMetrics() (float64, uint64) {
	samples := []metrics.Sample{
		{Name: "/cpu/classes/gc/total:cpu-seconds"},
		{Name: "/gc/cycles/total:gc-cycles"},
	}
	metrics.Read(samples)
	return samples[0].Value.Float64(), samples[1].Value.Uint64()
}

func run(source string) map[string]any {
	runtime.GC()
	gcBefore, cyclesBefore := readRuntimeMetrics()
	start := time.Now()
	var wg sync.WaitGroup
	checksums := make([]int, workers)
	for worker := range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			// A bounded ring approximates responses still owned by downstream work.
			responseRing := make([][]segment, 32)
			for i := worker; i < requests; i += workers {
				key := i % len(responseRing)
				responseRing[key] = rewritePlaylist(source, "?version="+strconv.Itoa(i))
				checksums[worker] += len(responseRing[key])
			}
			runtime.KeepAlive(responseRing)
		}()
	}
	wg.Wait()
	elapsed := time.Since(start).Seconds()
	gcAfter, cyclesAfter := readRuntimeMetrics()
	total := 0
	for _, count := range checksums {
		total += count
	}
	if total != segments*requests {
		panic("rewrite count mismatch")
	}
	return map[string]any{
		"wall_seconds": elapsed, "gc_cpu_seconds": gcAfter - gcBefore,
		"gc_cycles": cyclesAfter - cyclesBefore, "requests": requests,
	}
}

func main() {
	runtime.GOMAXPROCS(workers)
	source := makePlaylist()
	run(source)
	var measured []map[string]any
	for range 5 {
		measured = append(measured, run(source))
	}
	if err := json.NewEncoder(os.Stdout).Encode(measured); err != nil {
		panic(err)
	}
}
