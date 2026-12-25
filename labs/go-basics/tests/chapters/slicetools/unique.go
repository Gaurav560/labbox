package main

import (
	"slices"

	slicetools "labbox/lab/09-more-slices"
	"labbox/lab/check/kit"
)

func unique() {
	for _, c := range []struct{ items, want []string }{
		{[]string{"Pune", "Goa", "Pune"}, []string{"Pune", "Goa"}},
		{[]string{"box", "tape", "box", "label", "tape"}, []string{"box", "tape", "label"}},
		{[]string{"a", "a", "a"}, []string{"a"}},
		{[]string{"b", "a"}, []string{"b", "a"}},
		{[]string{"Goa", "goa", "Goa"}, []string{"Goa", "goa"}},
		{[]string{"Pune", "Goa", "Agra", "Goa", "Surat", "Kochi", "Delhi", "Pune", "Nashik", "Indore"}, []string{"Pune", "Goa", "Agra", "Surat", "Kochi", "Delhi", "Nashik", "Indore"}},
	} {
		call := kit.Call("Unique(%q)", c.items)
		for range 100 { // an answer that reads the items out of a map has the right order now and then, by luck
			got := slicetools.Unique(c.items)
			if slices.Equal(got, c.want) {
				continue
			}
			why := ""
			if slices.Equal(slices.Sorted(slices.Values(got)), slices.Sorted(slices.Values(c.want))) {
				why = "The items are right, but they must stay in the order in which each one first came. (A map does not keep an order.)"
			} else if len(got) == 0 {
				why = "Nothing was kept. An item is new when it is not in the set yet: is the question the wrong way round?"
			} else if len(got) > len(c.want) {
				why = "Some came more than once. The set has to remember every item that was there, not only the one before."
			} else if c.items[0] == "Goa" {
				why = "Goa and goa are two texts: keep them as they are."
			} else if len(got) < len(c.want) {
				why = "Every item comes back once, also the one that is there several times."
			}
			kit.Fail(c.want, got, "%s gave %q, but it should be %q. %s", call, got, c.want, why)
		}
	}
	call := kit.Call("Unique(nil)")
	if got := slicetools.Unique([]string(nil)); got == nil { // with a type, so that a generic Unique compiles too
		kit.Fail("[]string{}", "nil", "%s gave nil, but it should be an empty slice, []string{}. Start your result with that, and it is right for every list.", call)
	} else if len(got) > 0 {
		kit.Fail("[]", got, "%s gave %q, but no items go in, so none should come out.", call, got)
	}
	kit.Pass("Each item once, in the order it first came, and an empty slice instead of nil when there is nothing.")
}
