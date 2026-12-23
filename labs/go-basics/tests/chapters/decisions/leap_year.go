package main

import (
	decisions "labbox/lab/04-decisions"
	"labbox/lab/check/kit"
)

func leap_year() {
	for _, c := range []struct {
		year int
		want bool
		why  string
	}{
		{2024, true, "2024 can be divided by 4."},
		{2023, false, "2023 cannot be divided by 4."},
		{1900, false, "1900 can be divided by 100, but not by 400."},
		{2000, true, "2000 can be divided by 400, so it is a leap year again."},
		{2100, false, "2100 can be divided by 100, but not by 400."},
		{1600, true, "1600 can be divided by 400, so it is a leap year again."},
		{2019, false, "2019 cannot be divided by 4."},
	} {
		call := kit.Call("IsLeapYear(%d)", c.year)
		if got := decisions.IsLeapYear(c.year); got != c.want {
			kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, c.why)
		}
	}
	kit.Pass("Right for 1900 and for 2000 too: the rule, its exception, and the exception to the exception.")
}
