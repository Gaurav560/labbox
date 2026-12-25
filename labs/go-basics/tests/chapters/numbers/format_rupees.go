package main

import (
	numbers "labbox/lab/03-numbers-and-text"
	"labbox/lab/check/kit"
	"strings"
)

func format_rupees() {
	for _, c := range []struct {
		paise int
		want  string
	}{{1250, "₹12.50"}, {5, "₹0.05"}, {100, "₹1.00"}, {99, "₹0.99"}, {0, "₹0.00"}, {120000, "₹1200.00"}, {123456789, "₹1234567.89"}} {
		call := kit.Call("FormatRupees(%d)", c.paise)
		got := numbers.FormatRupees(c.paise)
		if got == c.want {
			continue
		}
		why := kit.Differ(c.want, got)
		switch got {
		case "₹50.12":
			why = " The two numbers are the wrong way round."
		case "₹125.00", "₹125.0":
			why = " One rupee is 100 paise."
		case "₹00.05":
			why = " Only the paise are filled up to two digits. The rupees stay as they are: %d."
		case "₹0.5", "₹1.0", "₹0.0", "₹1200.0", "₹12.5", "₹12", "₹1200", "₹0", "₹1":
			why = " The paise need two digits, always: 5 paise is 05."
		case "₹0. 5":
			why = " The empty place must be filled with a zero, not with a space."
		}
		switch {
		case c.paise > 1_000_000 && strings.HasPrefix(got, "₹123456"):
			why = " A big amount lost its last paisa: a float32 keeps only about 7 digits. Whole numbers with / and % are always exact."
		case !strings.Contains(got, "₹") && strings.Contains(got, "."):
			why = " The rupee sign, ₹, comes first. You can copy it from the lesson."
		}
		kit.Fail(c.want, got, "%s gave %q, but it should be %q.%s", call, got, c.want, why)
	}
	kit.Pass("Right, also for 5 paise and for exactly 1 rupee: there are always two digits after the dot.")
}
