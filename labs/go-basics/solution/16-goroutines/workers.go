//go:build ignore

// Chapter 16: six parcels, three workers, and a channel that ends.
package main

import (
	"fmt"
	"sync"
	"time"
)

func worker(id int, parcels <-chan string) {
	for p := range parcels {
		time.Sleep(100 * time.Millisecond)
		fmt.Printf("worker %d packed %s\n", id, p)
	}
}

func main() {
	start := time.Now()
	parcels := make(chan string, 6)
	for i := 1; i <= 6; i++ {
		parcels <- fmt.Sprintf("P-%d", i)
	}
	close(parcels)

	var wg sync.WaitGroup
	for id := 1; id <= 3; id++ {
		wg.Go(func() { worker(id, parcels) })
	}
	wg.Wait()
	fmt.Println("took", time.Since(start).Round(100*time.Millisecond))
}
