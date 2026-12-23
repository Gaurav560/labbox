package main

import (
	orders "labbox/lab/10-maps-and-structs"
	"labbox/lab/check/kit"
)

func busiest() {
	for _, c := range []struct {
		name string
		in   []orders.Order
		want string
		why  string
	}{
		{"two boxes, one tape and one more box", []orders.Order{{Item: "box", Qty: 2}, {Item: "tape", Qty: 1}, {Item: "box", Qty: 1}}, "box", "That is 3 boxes and 1 tape."},
		{"three tapes, two boxes and two more boxes", []orders.Order{{Item: "tape", Qty: 3}, {Item: "box", Qty: 2}, {Item: "box", Qty: 2}}, "box", "The boxes are 2 + 2 = 4 together. Add up each item before you compare."},
		{"three tapes, three labels and two boxes", []orders.Order{{Item: "tape", Qty: 3}, {Item: "label", Qty: 3}, {Item: "box", Qty: 2}}, "label", "Tapes and labels are equal with 3 each. Then the name that sorts first wins, every time: map order is random."},
		{"no orders at all", nil, "", "Nothing was sold."},
	} {
		kit.Call("Busiest for %s", c.name)
		for range 100 { // map order is random, so a missing tie rule shows only now and then
			if got := orders.Busiest(c.in); got != c.want {
				kit.Fail(c.want, got, "for %s, Busiest gave %q, but it should be %q. %s", c.name, got, c.want, c.why)
			}
		}
	}
	kit.Pass("Right every time, although map order is random: on a tie your rule decides, not luck.")
}
