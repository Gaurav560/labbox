package main

import (
	"context"
	"slices"
	"strings"
	"sync"
	"time"

	concurrent "labbox/lab/16-goroutines"
	"labbox/lab/check/kit"
)

// Each fetch waits until all five have begun. So they can only be done when they really run at the same time, however
// slow or fast this computer is. After 3 seconds the check gives up. The last item is ready first, so an answer in the
// order of finishing is in the wrong order.
func fetch_all() {
	items := []string{"a", "b", "c", "d", "e"}
	want := []string{"A", "B", "C", "D", "E"}
	var mu sync.Mutex
	begun, done, gaveUp := 0, 0, false
	all := make(chan struct{}) // closed when all five have begun
	late, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	fetch := func(item string) string {
		mu.Lock()
		begun++
		if begun == len(items) {
			close(all)
		}
		mu.Unlock()
		select {
		case <-all:
			time.Sleep(time.Duration(len(items)-slices.Index(items, item)) * 20 * time.Millisecond)
		case <-late.Done():
			mu.Lock()
			gaveUp = true
			mu.Unlock()
		}
		mu.Lock()
		done++
		mu.Unlock()
		return strings.ToUpper(item)
	}

	kit.Call("FetchAll with five items")
	got := concurrent.FetchAll(items, fetch)
	mu.Lock()
	finished, together := done, !gaveUp
	mu.Unlock()
	switch {
	case finished < len(items):
		kit.Fail(want, got, "FetchAll came back with %q while %d of the 5 fetches were still running. Wait for all of them before you return.", got, len(items)-finished)
	case !together:
		kit.Fail("5 fetches at the same time", "one after another", "the fetches did not run at the same time: after 3 seconds, fewer than 5 had begun. Start each fetch in a goroutine of its own, and wait only after the loop.")
	case slices.Equal(got, want):
	case slices.Equal(slices.Sorted(slices.Values(got)), want):
		kit.Fail(want, got, "FetchAll gave %q, the results in the order in which they finished. They must be in the order of the items: item 0 first.", got)
	default:
		kit.Fail(want, got, "FetchAll gave %q, but it should be %q.", got, want)
	}
	kit.Call("FetchAll(nil, strings.ToUpper)")
	if got := concurrent.FetchAll(nil, strings.ToUpper); len(got) != 0 {
		kit.Fail("[]", got, "FetchAll without any items gave %q, but it should be empty.", got)
	}
	kit.Pass("All five fetches ran at the same time, you waited for every one, and the results are in the order of the items.")
}
