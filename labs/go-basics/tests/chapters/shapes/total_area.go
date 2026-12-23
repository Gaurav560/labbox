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
	for _, c := range []struct {
		list string
		in   []shapes.Shape
		want float64
	}{
		{"[]Shape{Rect{3, 4}, Circle{1}}", []shapes.Shape{shapes.Rect{W: 3, H: 4}, shapes.Circle{R: 1}}, 15.14},
		{"[]Shape{Rect{2.5, 2}}", []shapes.Shape{shapes.Rect{W: 2.5, H: 2}}, 5},
		{"[]Shape{Circle{2}, Circle{2}}", []shapes.Shape{shapes.Circle{R: 2}, shapes.Circle{R: 2}}, 25.13},
		{"nil", nil, 0},
	} {
		call := kit.Call("TotalArea(%s)", c.list)
		got := shapes.TotalArea(c.in)
		if got == c.want {
			continue
		}
		why := ""
		switch {
		case c.want == 25.13 && got == 25.14:
			why = "Add the areas first, and round once at the end."
		case math.Abs(got-c.want) < 0.01:
			why = "The sum is right. Now round it to 2 decimals."
		}
		kit.Fail(c.want, got, "%s gave %v, but it should be %v. %s", call, got, c.want, why)
	}
	kit.Call("TotalArea with a square of 3 by 3")
	if got := shapes.TotalArea([]shapes.Shape{square{3}, shapes.Rect{W: 1, H: 1}}); got != 10 {
		kit.Fail(10, got, "with a new kind of shape in the list, a square of 3 by 3 beside a Rect{1, 1}, TotalArea gave %v, but it should be 10. Ask every shape for its Area(), whatever kind it is.", got)
	}
	kit.Pass("Right, and it even added up a square, a shape your file has never heard of: having an Area() is enough.")
}
