package main

import (
	"fmt"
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
		case c.marks == 95 && decisions.Grade(80) == "A":
			why = " 80 is an A with your code, and 95 is not. An A is for 80 and everything above it: the question is >= 80."
		case c.marks == 95 && got == "C", c.marks == 95 && got == "B":
			why = " 95 is also more than 40 and more than 60. The first test that is true wins, so begin with the highest grade."
		case (c.marks == 80 || c.marks == 60 || c.marks == 40) && decisions.Grade(c.marks+1) != c.want:
			why = fmt.Sprintf(" %s begins at %d.", c.want, c.marks)
		case c.marks == 80, c.marks == 60, c.marks == 40:
			why = " The limit itself belongs to the better grade. Is your test \"more than\", or \"at least\"?"
		case (c.marks == 100 || c.marks == 0) && got == "Invalid":
			why = " 0 and 100 are possible marks."
		case c.marks == 79 && got == "A":
			why = " 79 is below 80. With || one true side is enough, and with && both sides have to be true: which one belongs there?"
		default:
			why = fmt.Sprintf(" %s is for marks from %s.", c.want, map[string]string{"A": "80 to 100", "B": "60 to 79", "C": "40 to 59", "F": "0 to 39"}[c.want])
		}
		kit.Fail(c.want, got, "%s gave %q, but it should be %q.%s", call, got, c.want, why)
	}
	kit.Pass("All the edges are right: 80, 60 and 40 themselves, 0 and 100, and the impossible marks on both sides.")
}
