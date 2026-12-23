package main

import (
	hello "labbox/lab/02-functions"
	"labbox/lab/check/kit"
)

func total_minutes() {
	for _, c := range [][3]int{{2, 15, 135}, {0, 45, 45}, {1, 0, 60}, {0, 0, 0}, {10, 59, 659}} {
		hours, minutes, want := c[0], c[1], c[2]
		call := kit.Call("TotalMinutes(%d, %d)", hours, minutes)
		got := hello.TotalMinutes(hours, minutes)
		if got == want {
			continue
		}
		why := ""
		switch {
		case got == (hours+minutes)*60:
			why = "The 15 minutes were multiplied by 60 as well. Only the hours need that."
		case got == hours+minutes:
			why = "An hour counts as 60 minutes, not as 1."
		case got == hours*60:
			why = "The hours are right. The extra minutes are still missing."
		}
		kit.Fail(want, got, "%s gave %d, but it should be %d. %s", call, got, want, why)
	}
	kit.Pass("Right for every pair: two ints go in, one int comes out.")
}
