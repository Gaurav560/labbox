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
		if near(got, want) {
			continue
		}
		why := ""
		switch got {
		case 2 * (r.W + r.H):
			why = "That is the way round the rectangle. The area is width times height."
		case r.W + r.H:
			why = "That is width plus height. The area is width times height."
		case math.Floor(r.W) * math.Floor(r.H):
			why = "The decimals are lost. A width can be 2.5, so do not make an int of it."
		}
		kit.Fail(want, got, "%s gave %v, but it should be %v. %s", call, got, want, why)
	}
	for _, r := range []float64{2, 1, 3} { // with radius 2 alone, the wrong 2 * pi * r gives the same number
		want := math.Pi * r * r
		call := kit.Call("Circle{R: %v}.Area()", r)
		got := shapes.Shape(shapes.Circle{R: r}).Area()
		if near(got, want) {
			continue
		}
		why := ""
		switch {
		case near(got, 2*math.Pi*r):
			why = "That is 2 times pi times the radius, the way round the circle. The area is pi times the radius times the radius."
		case near(got, math.Pi*r):
			why = "That is pi times the radius. The radius counts twice: times the radius, and times the radius again."
		case near(got, 3.14*r*r):
			why = "Very near. Use math.Pi for pi: 3.14 is too short."
		case near(got, math.Round(want)), near(got, math.Round(want*10)/10), near(got, math.Round(want*100)/100):
			why = "That is rounded already. Area should give the exact number. The rounding comes later, once, in TotalArea."
		case math.Abs(got-want) < 0.02*r*r:
			why = "Very near. Take pi from math.Pi, and do not round here."
		}
		kit.Fail(want, got, "%s gave %v, but it should be %v. %s", call, got, want, why)
	}
	kit.Pass("Both methods are right, and the one of Circle is all yours. Each type has an Area() now, so both are Shapes.")
}

// near says whether two results of the same sum are equal, but for the last digits of a float.
func near(a, b float64) bool { return math.Abs(a-b) < 1e-9 }
