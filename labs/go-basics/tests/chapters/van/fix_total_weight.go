package main

import (
	van "labbox/lab/06-finding-bugs"
	"labbox/lab/check/kit"
)

func fix_total_weight() {
	for _, c := range []struct {
		weights []int
		want    int
	}{{[]int{4, 12, 7}, 23}, {[]int{4}, 4}, {[]int{30, 40}, 70}, {[]int{}, 0}} {
		call := kit.Call("TotalWeight(%v)", c.weights)
		got := van.TotalWeight(c.weights)
		if got == c.want {
			continue
		}
		why := kit.Remembers(func() any { return van.TotalWeight(c.weights) })
		n := len(c.weights)
		switch {
		case why != "":
		case n == 0:
			why = "An empty van weighs nothing."
		case got == c.want-c.weights[0]:
			why = "The first parcel is missing. Which positions does the loop visit?"
		case n == 1:
			why = "There is only this one parcel, so nothing else belongs in the total."
		case got == 0:
			why = kit.Hidden(kit.Body("06-finding-bugs/van.go", "TotalWeight"))
		case got == c.weights[0]:
			why = "That is only the first parcel. Does the function return inside the loop?"
		case got == c.weights[n-1]:
			why = "That is only the last parcel. = puts a weight in the place of the old total, and += adds to it."
		case got == c.want-c.weights[n-1]:
			why = "The last parcel is missing. Which positions does the loop visit?"
		case got == n*(n-1)/2:
			why = "Those are the positions, added up: 0, 1 and 2. Add the weight that stands at each position. (With only one name, range gives the positions.)"
		default:
			why = "Print i inside the loop: which positions does it visit?"
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Found and fixed: every parcel counts now, also when there is only one, and an empty van weighs 0.")
}
