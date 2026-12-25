//go:build ignore

// Chapter 16: eight vans, two phones, and an office that closes after half a second. Run it with: go run office.go
package main

import (
	"context"
	"fmt"
	"time"

	concurrent "labbox/lab/16-goroutines"
)

func main() {
	start := time.Now()
	clock := func() time.Duration { return time.Since(start).Round(100 * time.Millisecond) }
	ask := func(van string) string {
		fmt.Println(clock(), "calling", van)
		time.Sleep(200 * time.Millisecond)
		return van + " is fine"
	}

	ctx, cancel := context.WithTimeout(context.Background(), 500*time.Millisecond)
	defer cancel()
	vans := []string{"V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8"}
	fmt.Printf("%q\n", concurrent.AskAll(ctx, vans, 2, ask))
	fmt.Println("took", clock())
}
