package main

import (
	"strings"

	report "labbox/lab/18-capstone"
	"labbox/lab/check/kit"
)

func busiest_depot() {
	for _, c := range []struct {
		kg   map[string]int
		want string
		why  string
	}{
		{map[string]int{"Pune": 26, "Mumbai": 13, "Delhi": 9}, "Pune", "Pune has the most kilograms."},
		{map[string]int{"Agra": 3, "Surat": 30}, "Surat", "Surat has the most kilograms."},
		{map[string]int{"Pune": 7, "Goa": 7, "Agra": 3}, "Goa", "Pune and Goa are equal with 7 kg each. Then the name that sorts first wins, every time."},
		{map[string]int{}, "", "There are no depots."},
	} {
		call := kit.Call("BusiestDepot with %v", c.kg)
		for range 100 { // map order is random, so a missing tie rule shows only now and then
			if got := report.BusiestDepot(report.Report{PerDepot: c.kg}); got != c.want {
				if got != "" && strings.Trim(got, "0123456789") == "" {
					c.why = "That is a number of kilograms, and the question is which depot."
				}
				kit.Fail(c.want, got, "%s gave %q, but it should be %q. %s", call, got, c.want, c.why)
			}
		}
	}
	kit.Pass("Right every time, on a tie too, although map order is random. With this you have finished Go from zero: well done.")
}
