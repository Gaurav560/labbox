// Chapter 8: strings. Run it with: go run run.go
package words

import (
	"strings"
	"unicode"
)

// CleanName trims a name, keeps one space between words, and capitalises each word.
func CleanName(raw string) string {
	parts := strings.Fields(raw)
	for i, w := range parts {
		runes := []rune(strings.ToLower(w))
		runes[0] = unicode.ToUpper(runes[0])
		parts[i] = string(runes)
	}
	return strings.Join(parts, " ")
}

// CountWords counts the words separated by spaces, tabs or new lines.
func CountWords(text string) int {
	return len(strings.Fields(text))
}
