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
		got := till.Total(c.prices)
		if got == c.want {
			continue
		}
		why := kit.Remembers(func() any { return till.Total(c.prices) })
		if n := len(c.prices); n > 1 && why == "" {
			switch got {
			case 0:
				why = kit.Hidden(kit.Body("07-slices-and-errors/till.go", "Total"))
			case n:
				why = "That is how many prices there are. Add the price itself."
			case c.want / 100:
				why = "That is the sum in rupees. The prices are in paise, and the total stays in paise too."
			case n * (n - 1) / 2: // 0 + 1 + 2 ...
				why = "That is the sum of the positions, not of the prices. With only one name, range gives the positions 0, 1, 2 and so on. Write two names: for _, p := range prices."
			case c.prices[0]:
				why = "That is only the first price. Does the function return inside the loop, in the first lap?"
			case c.prices[n-1]:
				if till.Total([]int{1, 2, 4}) == 6 { // 2000 of 1500 and 2000 can be both: the last one alone, or the first one missing
					why = "The first price is missing: it stands at position 0."
					break
				}
				why = "That is only the last price. Does the total start again in every lap? And = puts a new number in place of the old one, while += adds to it."
			}
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Right for one price, for many, and for none at all: an empty slice gives 0.")
}
