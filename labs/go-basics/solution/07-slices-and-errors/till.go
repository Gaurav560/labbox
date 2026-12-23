// Chapter 7: the depot counter's till. Run it with: go run run.go
package till

import (
	"errors"
	"strconv"
	"strings"
)

// Total adds up all prices (in paise).
func Total(prices []int) int {
	total := 0
	for _, p := range prices {
		total += p
	}
	return total
}

var errAmount = errors.New("amount must look like 12 or 12.50")

// ParseAmount turns "12.50" into 1250 paise and "7" into 700. Anything else gives 0 and an error.
func ParseAmount(text string) (int, error) {
	rupeesText, paiseText, hasDot := strings.Cut(text, ".")
	if !hasDot {
		paiseText = "00"
	}
	rupees, rupeesErr := strconv.Atoi(rupeesText)
	paise, paiseErr := strconv.Atoi(paiseText)
	// Atoi reads a sign too, and "-0" comes back as 0, so look for signs in the text itself.
	if rupeesErr != nil || paiseErr != nil || len(paiseText) != 2 || strings.ContainsAny(text, "+-") {
		return 0, errAmount
	}
	return rupees*100 + paise, nil
}
