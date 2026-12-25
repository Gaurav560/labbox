package main

import (
	"fmt"
	"maps"
	"runtime"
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

// mostAtOnce counts the texts once more, on one processor only. There a goroutine that starts has to wait for its turn, so
// nothing depends on luck: goroutines that are all started first and waited for later are all there at the same moment.
func mostAtOnce(texts []string) int {
	defer runtime.GOMAXPROCS(runtime.GOMAXPROCS(1))
	before, most := runtime.NumGoroutine()+1, 0 // the one that looks is no goroutine of the answer
	end, ended := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(ended)
		for {
			most = max(most, runtime.NumGoroutine()-before)
			select {
			case <-end:
				return
			default:
				runtime.Gosched()
			}
		}
	}()
	concurrent.CountWords(texts)
	close(end)
	<-ended
	return most
}

func word_counts() {
	call := kit.Call("CountWords([]string{\"go go\", \"Go fast\"})")
	small := map[string]int{"go": 3, "fast": 1}
	body := kit.Body("16-goroutines/concurrent.go", "CountWords")
	before := goroutinesCreated()
	if got := concurrent.CountWords([]string{"go go", "Go fast"}); !maps.Equal(got, small) {
		nothing := len(got) == 0 // now: goroutines that nobody waited for may still write into it
		shown := "map[]"
		if !nothing {
			shown = fmt.Sprint(got)
		}
		why := ""
		switch {
		case shown == fmt.Sprint(small):
			shown, why = "too little", "The numbers came in only after it had come back. Wait for all of its goroutines first."
		case nothing && strings.Count(body, "map[string]int{}")+strings.Count(body, "make(map[string]int") > 1:
			why = "There are two maps: the := inside the goroutine makes a new one, and nobody ever sees it again. Count in the map that you give back."
		case nothing && goroutinesCreated()-before >= 2:
			why = "It came back before its goroutines had counted anything. Wait for all of them first."
		case nothing:
		case got["Go"] > 0:
			why = "\"Go\" and \"go\" are the same word here: turn the text into small letters first."
		case maps.Equal(got, map[string]int{"go": 1, "fast": 1}):
			why = "A word that comes again must be added to its count."
		}
		kit.Fail(small, shown, "%s gave %s, but it should be %v. %s", call, shown, small, why)
	}

	kit.Call("CountWords for 200 texts")
	texts := make([]string, 200)
	for i := range texts {
		texts[i] = strings.Repeat("Go go GOPHER parcel ", 50)
	}
	want := map[string]int{"go": 20000, "gopher": 10000, "parcel": 10000}
	fewest, most := uint64(1<<62), uint64(0)
	for range 5 { // a mistake with goroutines does not show every time
		before = goroutinesCreated()
		got := concurrent.CountWords(texts)
		created := goroutinesCreated() - before
		fewest, most = min(fewest, created), max(most, created)
		if !maps.Equal(got, want) {
			why := "Either it came back before every goroutine was done, or two of them wrote the map at the same moment."
			if got[""] > 0 {
				why = "The texts end with a space, and strings.Split makes an empty word there. strings.Fields gives only the words."
			}
			kit.Fail(want, got, "for 200 texts at once, CountWords gave %v, but it should be %v. %s", got, want, why)
		}
	}
	started := fmt.Sprintf("%d goroutines", fewest)
	switch {
	case fewest == 0:
		started = "no goroutine"
	case fewest == 1:
		started = "one goroutine"
	}
	if fewest < uint64(len(texts)) {
		kit.Fail("200 goroutines", started, "the counts are right, but CountWords started %s for 200 texts. The task asks for one goroutine for each text.", started)
	}
	if most > uint64(3*len(texts)) { // a few more than one for each text may help, one for each word is another plan
		kit.Fail("200 goroutines", fmt.Sprintf("%d goroutines", most), "the counts are right, but CountWords started %d goroutines for 200 texts. The task asks for one goroutine for each text, not for each word.", most)
	}
	if mostAtOnce(texts) < 2 {
		kit.Fail("many goroutines at the same time", "one after another", "the counts are right, but your goroutines run one after another: each of them is done before the next one starts. Start them all in the loop, and call Wait after the loop.")
	}

	call = kit.Call("CountWords(nil)")
	if got := concurrent.CountWords(nil); got == nil {
		kit.Fail("an empty map", "nil", "%s gave nil, but it should be an empty map.", call)
	} else if len(got) > 0 {
		kit.Fail("map[]", got, "%s gave %v, but there were no texts.", call, got)
	}
	kit.Pass("Right five times over with 200 goroutines: no two of them ever wrote the map at the same moment.")
}
