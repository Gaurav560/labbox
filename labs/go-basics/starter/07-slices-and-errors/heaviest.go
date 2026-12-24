//go:build ignore

// Chapter 7: the heaviest parcel, out of a slice or out of any number of weights.
package main

import "fmt"

func heaviest(weights []int) int {
	best := 0
	for _, w := range weights {
		if w > best {
			best = w
		}
	}
	return best
}

func heaviestOf(weights ...int) int {
	return heaviest(weights)
}

func main() {
	van := []int{4, 12, 7}
	fmt.Println(heaviest(van))
	fmt.Println(heaviestOf(4, 12, 7), heaviestOf(9), heaviestOf())
	fmt.Println(heaviestOf(van...))
}
