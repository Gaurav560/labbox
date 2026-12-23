package main

import (
	loops "labbox/lab/05-loops"
	"labbox/lab/check/kit"
)

func sum_to() {
	for _, c := range [][2]int{{5, 15}, {2, 3}, {1, 1}, {100, 5050}, {0, 0}, {-3, 0}} {
		n, want := c[0], c[1]
		call := kit.Call("SumTo(%d)", n)
		got := loops.SumTo(n)
		if got == want {
			continue
		}
		why := ""
		switch {
		case n > 0 && got == want-n:
			why = "The last number is missing from the sum. How long does your loop go on?"
		case n == 5 && got == 1:
			why = "That is only the first number. Does the function return inside the loop, before the next round?"
		case n > 0 && got == n:
			why = "That is only the last number. Does the total start again at 0 in every round?"
		}
		kit.Fail(want, got, "%s gave %d, but it should be %d. %s", call, got, want, why)
	}
	kit.Pass("Right for every n, also for 0 and for a negative one: then the loop never runs, and the total stays 0.")
}
