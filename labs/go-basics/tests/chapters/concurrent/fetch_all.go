package main

import (
	"context"
	"fmt"
	"runtime"
	"slices"
	"strings"
	"sync"
	"time"

	concurrent "labbox/lab/16-goroutines"
	"labbox/lab/check/kit"
)

// sleeping says whether the goroutine that called FetchAll (the first one of this program) lies in time.Sleep. With a
// WaitGroup or a channel it waits in another way.
func sleeping() bool {
	trace := make([]byte, 1<<16)
	return strings.Contains(string(trace[:runtime.Stack(trace, true)]), "goroutine 1 [sleep")
}

// Each fetch waits until all five have begun. So they can only be done when they really run at the same time, however
// slow or fast this computer is. After 3 seconds the check gives up. The last item is ready first, so an answer in the
// order of finishing is in the wrong order. An answer that sleeps in place of waiting has guessed how long a fetch takes:
// the slowest fetch then goes on until FetchAll has come back without it (or for 5 seconds, when it does wait after all).
func fetch_all() {
	items := []string{"a", "b", "c", "d", "e"}
	want := []string{"A", "B", "C", "D", "E"}
	var mu sync.Mutex
	begun, done, gaveUp, slept := 0, 0, false, false
	back := make(chan struct{}) // closed when FetchAll has come back
	all := make(chan struct{})  // closed when all five have begun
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
			if item == items[0] && sleeping() {
				mu.Lock()
				slept = true
				mu.Unlock()
				select {
				case <-back:
				case <-time.After(5 * time.Second):
				}
			}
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
	finished, together, guessed, started := done, !gaveUp, slept, begun
	mu.Unlock()
	close(back)
	switch {
	case finished < len(items) && guessed:
		kit.Fail("all 5 fetches are done", fmt.Sprintf("%d of 5 fetches are done", finished), "one fetch took longer this time, and FetchAll came back without it. time.Sleep only guesses how long the fetches take. Count the goroutines with a sync.WaitGroup: Wait goes on exactly when the last one is done.")
	case started > 0 && started < len(items) && finished == started:
		kit.Fail(want, got, "FetchAll gave %q: only %d of the 5 items were fetched. Does the loop go to the last one?", got, started)
	case finished < len(items):
		why := ""
		if strings.Contains(kit.Body("16-goroutines/concurrent.go", "FetchAll"), "wg.Wait()") {
			why = " You do call wg.Wait(). Is wg.Done() called before the work is done? defer wg.Done() calls it at the very end."
		}
		kit.Fail(want, got, "FetchAll came back with %q while %d of the 5 fetches were still running. Wait for all of them before you return.%s", got, len(items)-finished, why)
	case !together:
		kit.Fail("5 fetches at the same time", "one after another", "the fetches did not run at the same time: after 3 seconds, fewer than 5 had begun. Start each fetch in a goroutine of its own, and wait only after the loop.")
	case started > len(items):
		kit.Fail("5 calls of fetch", fmt.Sprintf("%d calls of fetch", started), "fetch was called %d times for 5 items. Every item is fetched once: a fetch takes time, and the other side has to answer each of them.", started)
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
