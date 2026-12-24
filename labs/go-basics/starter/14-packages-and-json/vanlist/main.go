// Chapter 14: a small project of its own. Its second package lives in the folder store.
package main

import (
	"fmt"

	"example.com/vanlist/store"
)

func main() {
	if err := store.Save("van7.json", []string{"P-101", "P-102", "P-103"}); err != nil {
		fmt.Println("could not save the list:", err)
		return
	}
	ids, err := store.Load("van7.json")
	fmt.Println(len(ids), "parcels:", ids, err)
}
