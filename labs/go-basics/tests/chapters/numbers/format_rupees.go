package main

import (
	numbers "labbox/lab/03-numbers-and-text"
	"labbox/lab/check/kit"
)

func format_rupees() {
	for _, c := range []struct {
		paise int
		want  string
	}{{1250, "₹12.50"}, {5, "₹0.05"}, {100, "₹1.00"}, {99, "₹0.99"}, {0, "₹0.00"}, {120000, "₹1200.00"}} {
		call := kit.Call("FormatRupees(%d)", c.paise)
		got := numbers.FormatRupees(c.paise)
		if got == c.want {
			continue
		}
		why := kit.Differ(c.want, got)
		switch got {
		case "₹0.5", "₹1.0", "₹0.0", "₹1200.0":
			why = " The paise need two digits, always: 5 paise is 05."
		case "₹0. 5":
			why = " The empty place must be filled with a zero, not with a space."
		}
		kit.Fail(c.want, got, "%s gave %q, but it should be %q.%s", call, got, c.want, why)
	}
	kit.Pass("Right, also for 5 paise and for exactly 1 rupee: there are always two digits after the dot.")
}
