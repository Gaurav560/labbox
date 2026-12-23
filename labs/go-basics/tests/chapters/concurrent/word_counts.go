package main

import (
	"maps"
	"runtime/metrics"
	"strings"

	concurrent "labbox/lab/16-goroutines"
	"labbox/lab/check/kit"
)

func goroutinesCreated() uint64 {
	s := []metrics.Sample{{Name: "/sched/goroutines-created:goroutines"}}
	metrics.Read(s)
	return s[0].Value.Uint64()
}

func word_counts() {
	call := kit.Call("CountWords([]string{\"go go\", \"Go fast\"})")
	small := map[string]int{"go": 3, "fast": 1}
	before := goroutinesCreated()
	if got := concurrent.CountWords([]string{"go go", "Go fast"}); !maps.Equal(got, small) {
		why := ""
		switch {
		case len(got) == 0 && goroutinesCreated()-before >= 2:
			why = "It came back before its goroutines had counted anything. Wait for all of them first."
		case len(got) == 0:
		case got["Go"] > 0:
			why = "\"Go\" and \"go\" are the same word here: turn the text into small letters first."
		case maps.Equal(got, map[string]int{"go": 1, "fast": 1}):
			why = "A word that comes again must be added to its count."
		}
		kit.Fail(small, got, "%s gave %v, but it should be %v. %s", call, got, small, why)
	}

	kit.Call("CountWords for 200 texts")
	texts := make([]string, 200)
	for i := range texts {
		texts[i] = strings.Repeat("Go go GOPHER parcel ", 50)
	}
	want := map[string]int{"go": 20000, "gopher": 10000, "parcel": 10000}
	fewest := uint64(1 << 62)
	for range 5 { // a mistake with goroutines does not show every time
		before = goroutinesCreated()
		got := concurrent.CountWords(texts)
		fewest = min(fewest, goroutinesCreated()-before)
		if !maps.Equal(got, want) {
			kit.Fail(want, got, "for 200 texts at once, CountWords gave %v, but it should be %v. Either it came back before every goroutine was done, or two of them wrote the map at the same moment.", got, want)
		}
	}
	if fewest < uint64(len(texts)) {
		kit.Fail("200 goroutines", fewest, "the counts are right, but CountWords started %d goroutines for 200 texts. The task asks for one goroutine for each text.", fewest)
	}

	call = kit.Call("CountWords(nil)")
	if got := concurrent.CountWords(nil); got == nil {
		kit.Fail("an empty map", "nil", "%s gave nil, but it should be an empty map.", call)
	} else if len(got) > 0 {
		kit.Fail("map[]", got, "%s gave %v, but there were no texts.", call, got)
	}
	kit.Pass("Right five times over with 200 goroutines: no two of them ever wrote the map at the same moment.")
}
