package main

import (
	"fmt"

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
			why = "The minutes were multiplied by 60 as well. Only the hours need that."
		case got == hours+minutes:
			why = "An hour counts as 60 minutes, not as 1."
		case got == hours+minutes*60:
			why = "The 60 belongs to the hours. The minutes are minutes already."
		case got == hours*100+minutes:
			why = "An hour has 60 minutes, not 100."
		case got == hours*60:
			why = "The hours are right. The extra minutes are still missing."
		}
		kit.Fail(want, got, "%s gave %d, but it should be %d. %s", call, got, want, why)
	}
	for _, c := range [][3]int{{135, 2, 15}, {45, 0, 45}, {60, 1, 0}, {0, 0, 0}, {659, 10, 59}} {
		total, wantHours, wantMinutes := c[0], c[1], c[2]
		call := kit.Call("HoursAndMinutes(%d)", total)
		var hours, minutes int
		hours, minutes = hello.HoursAndMinutes(total)
		if hours == wantHours && minutes == wantMinutes {
			continue
		}
		why := ""
		switch {
		case hours == wantMinutes && minutes == wantHours:
			why = "Both numbers are right, but they stand the wrong way round. The hours come first."
		case minutes >= 60:
			why = fmt.Sprintf("%d minutes are at least one more full hour: only what is left over stays with the minutes.", minutes)
		case hours == wantHours && minutes == total:
			why = "The hours are right. The minutes should be only what is left over after the full hours."
		case hours == wantHours:
			why = "The hours are right. The minutes should be what is left over after the full hours."
		case minutes == wantMinutes:
			why = "The minutes are right. The hours should be how many times 60 fits into the total."
		}
		kit.Fail(fmt.Sprint(wantHours, wantMinutes), fmt.Sprint(hours, minutes), "TotalMinutes is right. But %s gave %d and %d, and it should give %d and %d. %s", call, hours, minutes, wantHours, wantMinutes, why)
	}
	kit.Pass("Right in both directions: TotalMinutes takes two numbers and gives one, HoursAndMinutes takes one and gives two.")
}
