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
		why := ""
		if len(c.weights) > 0 && got == c.want-c.weights[0] {
			why = "The first parcel is missing. Which positions does the loop visit?"
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Found and fixed: every parcel counts now, also when there is only one, and an empty van weighs 0.")
}
