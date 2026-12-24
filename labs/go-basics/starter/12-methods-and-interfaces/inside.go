//go:build ignore

// Chapter 12: a van built around a van, and what is inside an interface value.
package main

import "fmt"

type Deliverer interface {
	MinutesFor(km int) int
}

type Bike struct{}
type Van struct{ Stops int }

func (Bike) MinutesFor(km int) int  { return km * 4 }
func (v Van) MinutesFor(km int) int { return km*2 + v.Stops*5 }

type CoolVan struct {
	Van
	Degrees int
}

func describe(d Deliverer) string {
	switch v := d.(type) {
	case Van:
		return fmt.Sprintf("a van with %d stops", v.Stops)
	case CoolVan:
		return fmt.Sprintf("a van with %d stops, cooled to %d degrees", v.Stops, v.Degrees)
	default:
		return fmt.Sprintf("no van, but a %T", v)
	}
}

func main() {
	cool := CoolVan{Van: Van{Stops: 2}, Degrees: 4}
	for _, d := range []Deliverer{Bike{}, Van{Stops: 3}, cool} {
		fmt.Println(d.MinutesFor(10), "minutes:", describe(d))
	}

	var answer any = 12
	kg, ok := answer.(int)
	fmt.Println(kg, ok)
	text, ok := answer.(string)
	fmt.Printf("%q %v\n", text, ok)
}
