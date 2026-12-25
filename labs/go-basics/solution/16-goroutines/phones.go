// Chapter 16: many vans, a few phones, and an office that closes. Try it with: go run office.go
package concurrent

import (
	"context"
	"sync"
)

// AskAll calls the vans, with never more than phones calls at the same moment, and begins no call after ctx is over. The
// answers are in the order of the vans, with "" for a van that nobody called.
func AskAll(ctx context.Context, vans []string, phones int, ask func(van string) string) []string {
	answers := make([]string, len(vans))
	waiting := make(chan int, len(vans))
	for i := range vans {
		waiting <- i
	}
	close(waiting)

	var wg sync.WaitGroup
	for range phones {
		wg.Go(func() {
			for i := range waiting {
				if ctx.Err() != nil {
					return
				}
				answers[i] = ask(vans[i])
			}
		})
	}
	wg.Wait()
	return answers
}
