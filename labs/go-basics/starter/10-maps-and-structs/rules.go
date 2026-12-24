//go:build ignore

// Chapter 10: a function is a value. Sort parcels by a rule, and number them.
package main

import (
	"cmp"
	"fmt"
	"slices"
)

type Parcel struct {
	ID     string
	Weight int
	City   string
}

func byWeight(a, b Parcel) int {
	return cmp.Compare(a.Weight, b.Weight)
}

func numbersAfter(last int) func() string {
	return func() string {
		last++
		return fmt.Sprintf("P-%d", last)
	}
}

func main() {
	nextID := numbersAfter(100)
	parcels := []Parcel{
		{ID: nextID(), Weight: 12, City: "Pune"},
		{ID: nextID(), Weight: 4, City: "Agra"},
		{ID: nextID(), Weight: 7, City: "Goa"},
	}
	fmt.Println(parcels)

	slices.SortFunc(parcels, byWeight)
	fmt.Println(parcels)

	km := map[string]int{"Pune": 150, "Goa": 590, "Agra": 1200}
	slices.SortFunc(parcels, func(a, b Parcel) int {
		return cmp.Compare(km[a.City], km[b.City])
	})
	fmt.Println(parcels)
}
