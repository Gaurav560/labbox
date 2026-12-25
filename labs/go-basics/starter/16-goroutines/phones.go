// Chapter 16: many vans, a few phones, and an office that closes. Try it with: go run office.go
package concurrent

import "context"

// TODO (task ask_all): call all the vans with only a few phones, until ctx is over. The lesson says what must be true.
func AskAll(ctx context.Context, vans []string, phones int, ask func(van string) string) []string {
	return nil
}
