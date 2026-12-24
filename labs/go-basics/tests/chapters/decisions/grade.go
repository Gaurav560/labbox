package main

import (
	"strings"

	decisions "labbox/lab/04-decisions"
	"labbox/lab/check/kit"
)

func grade() {
	for _, c := range []struct {
		marks int
		want  string
	}{{95, "A"}, {80, "A"}, {79, "B"}, {60, "B"}, {59, "C"}, {40, "C"}, {39, "F"}, {0, "F"}, {100, "A"}, {101, "Invalid"}, {-1, "Invalid"}} {
		call := kit.Call("Grade(%d)", c.marks)
		got := decisions.Grade(c.marks)
		if got == c.want {
			continue
		}
		why := kit.Differ(c.want, got)
		switch {
		case got == "":
		case strings.EqualFold(got, c.want): // Differ has said it: only the capital letters
		case c.want == "Invalid":
			why = " Marks go from 0 to 100. Ask about impossible marks before you ask about the grades."
		case c.marks == 95 && got == "C", c.marks == 95 && got == "B":
			why = " 95 is also more than 40 and more than 60. The first test that is true wins, so begin with the highest grade."
		case c.marks == 80 && got == "B", c.marks == 60 && got == "C", c.marks == 40 && got == "F":
			why = " The limit itself belongs to the better grade. Is your test \"more than\", or \"at least\"?"
		case (c.marks == 100 || c.marks == 0) && got == "Invalid":
			why = " 0 and 100 are possible marks."
		}
		kit.Fail(c.want, got, "%s gave %q, but it should be %q.%s", call, got, c.want, why)
	}
	kit.Pass("All the edges are right: 80, 60 and 40 themselves, 0 and 100, and the impossible marks on both sides.")
}
