// Chapter 15: a command-line program. Run it with: go run ./summary -top 3 expenses.csv
package main

import (
	"cmp"
	"errors"
	"flag"
	"fmt"
	"io/fs"
	"os"
	"slices"

	expenses "labbox/lab/15-files-and-cli"
)

func main() {
	top := flag.Int("top", 3, "how many categories to show")
	flag.Parse()
	path := flag.Arg(0)
	totals, err := expenses.ReadTotals(path)
	if errors.Is(err, fs.ErrNotExist) {
		fmt.Fprintf(os.Stderr, "File not found: %s\n", path)
		os.Exit(1)
	} else if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	names := make([]string, 0, len(totals))
	for name := range totals {
		names = append(names, name)
	}
	slices.SortFunc(names, func(a, b string) int { return cmp.Compare(totals[b], totals[a]) })
	for _, name := range names[:max(0, min(*top, len(names)))] {
		fmt.Printf("%s: %.2f\n", name, totals[name])
	}
}
