package main

import (
	"slices"

	slicetools "labbox/lab/09-more-slices"
	"labbox/lab/check/kit"
)

func top_n() {
	for _, c := range []struct {
		numbers []int
		n       int
		want    []int
	}{
		{[]int{72, 45, 90, 66}, 2, []int{90, 72}},
		{[]int{5, 1}, 5, []int{5, 1}},
		{[]int{4, 4, 1}, 2, []int{4, 4}},
		{[]int{3, 1, 2}, 0, []int{}},
		{[]int{}, 3, []int{}},
	} {
		given := slices.Clone(c.numbers)
		call := kit.Call("TopN(%v, %d)", c.numbers, c.n)
		got := slicetools.TopN(given, c.n)
		if !slices.Equal(got, c.want) {
			why := ""
			if ascending := slices.Sorted(slices.Values(c.numbers)); len(ascending) >= c.n && slices.Equal(got, ascending[:c.n]) {
				why = "Those are the smallest. Biggest first, please."
			} else if slices.Equal(slices.Sorted(slices.Values(got)), slices.Sorted(slices.Values(c.want))) {
				why = "The numbers are right, but not their order: the biggest stands first."
			} else if len(got) > len(c.want) {
				why = "That is more than was asked for."
			}
			kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, why)
		}
		if !slices.Equal(given, c.numbers) {
			kit.Fail(c.numbers, given, "the answer of %s is right, but the caller's own slice was changed: it is now %v. Work on a copy (slices.Clone).", call, given)
		}
	}
	kit.Pass("Right, biggest first, and the caller's slice is untouched, because you worked on a copy.")
}
