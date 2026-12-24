//go:build ignore

// Chapter 3: seconds as a clock shows them, and a number that has a name.
package main

import "fmt"

const secondsPerMinute = 60

func main() {
	seconds := 725
	fmt.Println(seconds/secondsPerMinute, seconds%secondsPerMinute)
	fmt.Printf("%d:%d\n", seconds/secondsPerMinute, seconds%secondsPerMinute)
	fmt.Printf("%d:%02d\n", seconds/secondsPerMinute, seconds%secondsPerMinute)
}
