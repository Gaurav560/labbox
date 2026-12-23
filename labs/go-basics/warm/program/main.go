// A whole program, so that linking one is in the cache too.
package main

import (
	"fmt"

	_ "warm"
)

func main() {
	fmt.Println("warm")
}
