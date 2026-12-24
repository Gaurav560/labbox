//go:build ignore

// Chapter 9: one function for lists of any type.
package main

import (
	"cmp"
	"fmt"
)

// CountOf says how often wanted stands in the list.
func CountOf[T comparable](items []T, wanted T) int {
	count := 0
	for _, it := range items {
		if it == wanted {
			count++
		}
	}
	return count
}

// Biggest gives the biggest item of a list that has at least one.
func Biggest[T cmp.Ordered](items []T) T {
	best := items[0]
	for _, it := range items {
		if it > best {
			best = it
		}
	}
	return best
}

func main() {
	fmt.Println(CountOf([]string{"Pune", "Goa", "Pune"}, "Pune"))
	fmt.Println(CountOf([]int{4, 12, 4, 7, 4}, 4))
	fmt.Println(Biggest([]int{4, 12, 7}), Biggest([]float64{2.5, 1.5}), Biggest([]string{"Goa", "Pune", "Agra"}))
}
