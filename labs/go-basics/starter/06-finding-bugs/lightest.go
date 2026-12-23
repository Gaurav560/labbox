//go:build ignore

// Chapter 6: the lightest parcel of three. This runs, nothing crashes, and the answer is wrong.
package main

import "fmt"

func lightest(weights []int) int {
	best := 0
	for _, w := range weights {
		if w < best {
			best = w
		}
	}
	return best
}

func main() {
	fmt.Println("lightest parcel:", lightest([]int{4, 12, 7}), "kg")
}
