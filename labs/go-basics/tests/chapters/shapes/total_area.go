package main

import (
	"math"

	shapes "labbox/lab/12-methods-and-interfaces"
	"labbox/lab/check/kit"
)

// A shape that the learner's file has never heard of.
type square struct{ side float64 }

func (s square) Area() float64 { return s.side * s.side }

func total_area() {
	same := func(a, b float64) bool { return math.Abs(a-b) < 1e-9 }
	for _, c := range []struct {
		list        string
		in          []shapes.Shape
		exact, want float64
	}{
		{"[]Shape{Rect{3, 4}, Circle{1}}", []shapes.Shape{shapes.Rect{W: 3, H: 4}, shapes.Circle{R: 1}}, 12 + math.Pi, 15.14},
		{"[]Shape{Rect{2.5, 2}}", []shapes.Shape{shapes.Rect{W: 2.5, H: 2}}, 5, 5},
		{"[]Shape{Circle{2}, Circle{2}}", []shapes.Shape{shapes.Circle{R: 2}, shapes.Circle{R: 2}}, 8 * math.Pi, 25.13},
		{"[]Shape{Circle{2}}", []shapes.Shape{shapes.Circle{R: 2}}, 4 * math.Pi, 12.57}, // the one sum that has to go up
		{"nil", nil, 0, 0},
	} {
		call := kit.Call("TotalArea(%s)", c.list)
		got := shapes.TotalArea(c.in)
		if got == c.want {
			continue
		}
		why := kit.Remembers(func() any { return shapes.TotalArea(c.in) })
		switch {
		case why != "":
		case !same(shapes.Shape(shapes.Rect{W: 3, H: 4}).Area(), 12), !same(shapes.Shape(shapes.Rect{W: 2.5, H: 2}).Area(), 5):
			why = "TotalArea builds on the Area() of Rect, and that is not right yet: finish that task first."
		case !same(shapes.Shape(shapes.Circle{R: 3}).Area(), 9*math.Pi):
			why = "TotalArea builds on the Area() of Circle, and that is not right yet: finish that task first."
		case len(c.in) > 0 && c.exact != c.want && same(got, c.exact):
			why = "The sum is right. Now round it to 2 decimals."
		case c.want == 25.13 && same(got, 25.14):
			why = "Add the areas first, and round once at the end."
		case c.want == 12.57 && got == 12.56:
			why = "The exact sum is 12.566..., and the rest was cut off there: int(...) does that. math.Round goes to the nearest number, and that is up."
		case len(c.in) == 2 && same(got, math.Round(c.in[1].Area()*100)/100):
			why = "That is only the last shape: = puts an area in the place of the old total, and += adds to it."
		case len(c.in) == 2 && same(got, math.Round(c.in[0].Area()*100)/100):
			why = "That is only the first shape. Does the function return inside the loop?"
		case c.want == 15.14 && (got == 15 || got == 15.1):
			why = "The task wants two decimals: times 100, then math.Round, then divided by 100. (And the total has to be a float64 all the way.)"
		case same(got, math.Round(c.exact*100)):
			why = "After math.Round the number still has to be divided by 100."
		}
		kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, why)
	}
	kit.Call("TotalArea with a square of 3 by 3")
	if got := shapes.TotalArea([]shapes.Shape{square{3}, shapes.Rect{W: 1, H: 1}}); got != 10 {
		kit.Fail(10, got, "with a new kind of shape in the list, a square of 3 by 3 beside a Rect{1, 1}, TotalArea gave %v, but it should be 10. Ask every shape for its Area(), whatever kind it is.", got)
	}
	kit.Pass("Right, and it even added up a square, a shape your file has never heard of: having an Area() is enough.")
}
