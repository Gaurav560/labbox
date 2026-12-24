//go:build ignore

// Chapter 11: one more parcel for the van. Who sees it?
package main

import "fmt"

func addParcel(weights []int, w int) {
	weights = append(weights, w)
	fmt.Println("inside addParcel:", weights)
}

func withParcel(weights []int, w int) []int {
	return append(weights, w)
}

func main() {
	van := []int{4, 12}
	addParcel(van, 7)
	fmt.Println("after addParcel:", van)

	van = withParcel(van, 7)
	fmt.Println("after withParcel:", van)
}
