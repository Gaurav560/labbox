package main

import (
	"math"

	shapes "labbox/lab/12-methods-and-interfaces"
	"labbox/lab/check/kit"
)

func areas() {
	for _, r := range []shapes.Rect{{W: 3, H: 4}, {W: 2.5, H: 2}, {W: 0, H: 0}} {
		want := r.W * r.H
		call := kit.Call("Rect{W: %v, H: %v}.Area()", r.W, r.H)
		got := shapes.Shape(r).Area() // a plain Rect must be a Shape: Area has no pointer receiver
		if math.Abs(got-want) < 1e-9 {
			continue
		}
		why := ""
		switch got {
		case 2 * (r.W + r.H):
			why = "That is the way round the rectangle. The area is width times height."
		case r.W + r.H:
			why = "That is width plus height. The area is width times height."
		}
		kit.Fail(want, got, "%s gave %v, but it should be %v. %s", call, got, want, why)
	}
	for _, r := range []float64{2, 1, 3} { // with radius 2 alone, the wrong 2 * pi * r gives the same number
		want := math.Pi * r * r
		call := kit.Call("Circle{R: %v}.Area()", r)
		got := shapes.Shape(shapes.Circle{R: r}).Area()
		if math.Abs(got-want) < 1e-9 {
			continue
		}
		why := ""
		switch {
		case math.Abs(got-2*math.Pi*r) < 1e-9:
			why = "That is 2 times pi times the radius, the way round the circle. The area is pi times the radius times the radius."
		case math.Abs(got-want) < 0.02*r*r:
			why = "Very near. Use math.Pi for pi: 3.14 is too short."
		}
		kit.Fail(want, got, "%s gave %v, but it should be %v. %s", call, got, want, why)
	}
	kit.Pass("Both methods are right. Rect and Circle each have an Area() now, so both are Shapes.")
}
