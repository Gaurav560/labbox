package main

import (
	"math"

	numbers "labbox/lab/03-numbers-and-text"
	"labbox/lab/check/kit"
)

func percent() {
	for _, c := range []struct {
		scored, total int
		want          float64
	}{{45, 50, 90}, {1, 3, 33.3}, {2, 3, 66.7}, {50, 50, 100}, {0, 50, 0}, {7, 0, 0}, {0, 0, 0}} {
		call := kit.Call("Percent(%d, %d)", c.scored, c.total)
		got := numbers.Percent(c.scored, c.total)
		if got == c.want {
			continue
		}
		why := ""
		switch {
		case c.total == 0 && !math.IsNaN(got) && !math.IsInf(got, 0):
			why = "The task wants 0 when total is 0."
		case c.total == 0:
			why = "Nothing can be divided by 0, so a total of 0 needs an answer of its own, before the division."
		case got == 0 && numbers.Percent(50, 50) != 0: // 50 / 50 is 1 for two ints as well
			why = "Two ints divide without a fraction, so 1 / 3 is 0. Turn both into float64 before you divide."
		case math.Abs(got-c.want) < 1e-9:
			why = "It is very near. Divide by 10 at the end: multiplying by 0.1 leaves such a tiny error."
		case math.Abs(got*100-c.want) < 0.1:
			why = "That is the part of 1. Times 100 makes it a percentage."
		case got == math.Round(c.want):
			why = "That is rounded to a whole number. The task asks for one decimal."
		case c.want == 66.7 && math.Abs(got-66.6) < 1e-9:
			why = "The exact number is 66.666..., and the rest was cut off there. math.Round goes to the nearest number, and that is up."
		case float32(got) == float32(c.want):
			why = "That number went through a float32, which keeps only about 7 digits. Use float64 all the way."
		case c.scored > 0 && math.Abs(got-100*float64(c.total)/float64(c.scored)) < 0.06:
			why = "That is total divided by scored. The part goes before the /, and the whole after it."
		case math.Abs(got-c.want) < 0.06:
			why = "The percentage is right. Now round it to one decimal."
		}
		kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, why)
	}
	kit.Pass("Right, rounded to one decimal, and a total of 0 gives 0.")
}
