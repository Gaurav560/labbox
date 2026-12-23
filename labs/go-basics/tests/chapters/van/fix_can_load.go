package main

import (
	van "labbox/lab/06-finding-bugs"
	"labbox/lab/check/kit"
)

func fix_can_load() {
	for _, c := range []struct {
		count, limit int
		want         bool
		why          string
	}{
		{9, 10, true, "There is one free place."},
		{10, 10, false, "The van is full: there are 0 free places."},
		{0, 0, false, "A van with room for 0 parcels can take none."},
		{0, 5, true, "An empty van has 5 free places."},
		{12, 10, false, "There are already 2 parcels too many."},
	} {
		call := kit.Call("CanLoad(%d, %d)", c.count, c.limit)
		if got := van.CanLoad(c.count, c.limit); got != c.want {
			kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, c.why)
		}
	}
	kit.Pass("Fixed: a full van says no, and one free place is enough for a yes. Bugs love such limits, so always try the limit itself.")
}
