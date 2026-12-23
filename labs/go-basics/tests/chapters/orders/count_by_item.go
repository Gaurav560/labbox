package main

import (
	"maps"

	orders "labbox/lab/10-maps-and-structs"
	"labbox/lab/check/kit"
)

func count_by_item() {
	for _, c := range []struct {
		name string
		in   []orders.Order
		want map[string]int
	}{
		{"two boxes, one tape and one more box", []orders.Order{{Item: "box", Qty: 2}, {Item: "tape", Qty: 1}, {Item: "box", Qty: 1}}, map[string]int{"box": 3, "tape": 1}},
		{"four labels", []orders.Order{{Item: "label", Qty: 4}}, map[string]int{"label": 4}},
	} {
		kit.Call("CountByItem for %s", c.name)
		got := orders.CountByItem(c.in)
		if maps.Equal(got, c.want) {
			continue
		}
		why := ""
		if maps.Equal(got, map[string]int{"box": 2, "tape": 1}) {
			why = "That counts the receipt lines. Add up each line's Qty."
		} else if got["box"] == 1 && got["tape"] == 1 {
			why = "The second box line replaced the first one. Add to what is there already."
		}
		kit.Fail(c.want, got, "for %s, CountByItem gave %v, but it should be %v. %s", c.name, got, c.want, why)
	}
	call := kit.Call("CountByItem(nil)")
	if got := orders.CountByItem(nil); got == nil {
		kit.Fail("an empty map", "nil", "%s gave nil, but it should be an empty map: whoever gets it may want to write into it, and writing into a nil map panics.", call)
	} else if len(got) > 0 {
		kit.Fail("map[]", got, "%s gave %v, but there were no orders.", call, got)
	}
	kit.Pass("The quantities add up for every item, and no orders give an empty map, not nil.")
}
