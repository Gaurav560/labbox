package main

import (
	eta "labbox/lab/17-testing"
	"labbox/lab/check/kit"
)

func fix_next_stop() {
	for _, c := range [][3]int{{0, 3, 1}, {1, 3, 2}, {2, 3, 0}, {4, 5, 0}, {3, 5, 4}, {0, 1, 0}} {
		index, count, want := c[0], c[1], c[2]
		call := kit.Call("NextStop(%d, %d)", index, count)
		got := eta.NextStop(index, count)
		if got == want {
			continue
		}
		why := ""
		switch {
		case index == count-1:
			why = "That was the last stop, so the van goes back to the depot at 0."
		case got == 0:
			why = "The van goes back to 0 only after the last stop."
		}
		kit.Fail(want, got, "%s gave %d, but it should be %d. %s", call, got, want, why)
	}
	kit.Pass("Green for every route: one stop further each time, and after the last one back to the depot.")
}
