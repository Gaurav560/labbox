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
		{"one Big Box and two big boxes", []orders.Order{{Item: "Big Box", Qty: 1}, {Item: "big box", Qty: 2}}, map[string]int{"Big Box": 1, "big box": 2}},
	} {
		kit.Call("CountByItem for %s", c.name)
		got := orders.CountByItem(c.in)
		if maps.Equal(got, c.want) {
			continue
		}
		why := ""
		more := orders.CountByItem([]orders.Order{{Item: "box", Qty: 5}, {Item: "box", Qty: 2}, {Item: "box", Qty: 1}})["box"] // 8 is right
		switch {
		case len(got) > 0 && c.name == "four labels" && got["label"] == 4:
			why = "The other ones are left from the call before. Make the map inside the function."
		case len(got) == 1 && len(c.want) == 2 && c.want["box"] == 3:
			why = "Only one line was counted. Is there a return inside the loop, or is the map made there, new for every line?"
		case len(got) == 1 && len(c.want) == 2:
			why = "The names are different texts: keep each one as it is on the receipt."
		case c.want["box"] == 3 && more == 3 && got["box"] == 2:
			why = "That counts the receipt lines. Add up each line's Qty."
		case c.want["box"] == 3 && more == 3:
			why = "The first line is missing: positions start at 0."
		case c.want["box"] == 3 && more == 5:
			why = "Only the first line of an item counts, or its biggest one. Add up each line's Qty."
		case c.want["box"] == 3 && more == 1:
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
