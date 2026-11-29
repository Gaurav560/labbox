package shapes

import (
	"encoding/json"
	"fmt"
	"math"
	"testing"
)

// Hidden checks (LabBox). Each test reports with @@RESULT and never fails, so every task reports.
func report(task string, passed bool, message string, expected, actual any) {
	if !passed && message != "" {
		message = "Not yet: " + message // Content standard: calm, never blaming
	}
	r := map[string]any{"task": task, "passed": passed, "message": message}
	if expected != nil {
		r["expected"], r["actual"] = fmt.Sprint(expected), fmt.Sprint(actual)
	}
	b, _ := json.Marshal(r)
	fmt.Println("@@RESULT " + string(b))
}

func guard(task string) {
	if p := recover(); p != nil {
		report(task, false, fmt.Sprintf("your code panicked: %v", p), nil, nil)
	}
}

func TestLabboxCheckAreas(t *testing.T) {
	defer guard("areas")
	if got := (Rect{W: 3, H: 4}).Area(); got != 12 {
		report("areas", false, fmt.Sprintf("Rect{3, 4}.Area() returned %v", got), 12, got)
		return
	}
	for _, r := range []float64{2, 1, 3} { // radius 2 alone cannot tell pi*r*r from 2*pi*r: both are 12.566
		want := math.Pi * r * r
		if got := (Circle{R: r}).Area(); math.Abs(got-want) > 1e-9 {
			msg := fmt.Sprintf("Circle{%v}.Area() returned %v", r, got)
			if math.Abs(got-2*math.Pi*r) < 1e-9 {
				msg += ". That is 2 times pi times r, the distance round the circle; the area is pi times r times r."
			}
			report("areas", false, msg, want, got)
			return
		}
	}
	if got := (Rect{}).Area(); got != 0 {
		report("areas", false, fmt.Sprintf("Rect{}.Area() returned %v", got), 0, got)
		return
	}
	report("areas", true, "Both methods work: a method is just a function with a receiver.", nil, nil)
}

func TestLabboxCheckTotalArea(t *testing.T) {
	defer guard("total_area")
	cases := []struct {
		in   []Shape
		want float64
	}{{[]Shape{Rect{3, 4}, Circle{1}}, 15.14}, {[]Shape{Circle{2}, Circle{2}}, 25.13}, {nil, 0}, {[]Shape{Rect{2.5, 2}}, 5}}
	for _, c := range cases {
		if got := TotalArea(c.in); got != c.want {
			report("total_area", false, fmt.Sprintf("TotalArea(%v) returned %v", c.in, got), c.want, got)
			return
		}
	}
	report("total_area", true, "Any type with Area() is a Shape, so your function works for shapes nobody has written yet.", nil, nil)
}
