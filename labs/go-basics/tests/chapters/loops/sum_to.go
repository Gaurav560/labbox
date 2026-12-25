package main

import (
	"strings"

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
		body := kit.Body("05-loops/loops.go", "SumTo")
		why := kit.Remembers(func() any { return loops.SumTo(n) })
		switch {
		case why != "":
		case n <= 0:
			why = "There is nothing to add up, so the answer is 0."
		case strings.Contains(body, "=+"):
			why = "=+ only puts the number in place of the old total. += adds it."
		case strings.Contains(body, "^"):
			why = "^ does not mean \"to the power of\" in Go. Write n * n."
		case got == 0:
			why = kit.Hidden(body)
		case got == want-n:
			why = "The last number is missing from the sum. How long does your loop go on?"
		case n == 5 && got == 1:
			why = "That is only the first number. Does the function return inside the loop, before the next round?"
		case got == n:
			why = "That is only the last number, or the number of rounds. The total must keep what it has (does it start again at 0 in every round?), and i is what you add to it."
		case got == n*n:
			why = "In every round n was added. Add i, the number of the round."
		case got == want+1:
			why = "That is one too many. With which number does the total start?"
		case n == 5 && got == 120:
			why = "The numbers were multiplied. A sum needs a +."
		}
		kit.Fail(want, got, "%s gave %d, but it should be %d. %s", call, got, want, why)
	}
	kit.Pass("Right for every n, also for 0 and for a negative one: then the loop never runs, and the total stays 0.")
}
