//go:build ignore

// Chapter 16: ask a driver where the van is, but do not wait for ever.
package main

import (
	"context"
	"fmt"
	"time"
)

func askDriver(pause time.Duration) <-chan string {
	answer := make(chan string, 1)
	go func() {
		time.Sleep(pause)
		answer <- "at MG Road"
	}()
	return answer
}

func whereIs(ctx context.Context, pause time.Duration) (string, error) {
	select {
	case place := <-askDriver(pause):
		return place, nil
	case <-ctx.Done():
		return "", ctx.Err()
	}
}

func main() {
	for _, pause := range []time.Duration{100 * time.Millisecond, 2 * time.Second} {
		select {
		case place := <-askDriver(pause):
			fmt.Println("the van is", place)
		case <-time.After(500 * time.Millisecond):
			fmt.Println("no answer, we try again later")
		}
	}

	ctx, cancel := context.WithTimeout(context.Background(), 500*time.Millisecond)
	defer cancel()
	place, err := whereIs(ctx, 2*time.Second)
	fmt.Printf("%q %v\n", place, err)
}
