package main

import (
	till "labbox/lab/07-slices-and-errors"
	"labbox/lab/check/kit"
)

func total() {
	for _, c := range []struct {
		prices []int
		want   int
	}{{[]int{1500, 2000}, 3500}, {[]int{1}, 1}, {[]int{100, 200, 300, 400}, 1000}, {nil, 0}} {
		call := kit.Call("Total(%v)", c.prices)
		if got := till.Total(c.prices); got != c.want {
			kit.Fail(c.want, got, "%s gave %d, but it should be %d.", call, got, c.want)
		}
	}
	kit.Pass("Right for one price, for many, and for none at all: an empty slice gives 0.")
}
