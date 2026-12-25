package main

import (
	words "labbox/lab/08-strings"
	"labbox/lab/check/kit"
	"strings"
)

func count_words() {
	for _, c := range []struct {
		text string
		want int
	}{{"Go is fun", 3}, {"  lots   of   spaces  ", 3}, {"", 0}, {"hello, world", 2}, {"tab\tand\nnew line", 4}} {
		call := kit.Call("CountWords(%q)", c.text)
		got := words.CountWords(c.text)
		if got == c.want {
			continue
		}
		why := ""
		switch {
		case got > 0 && (got == len(c.text) || got == len(strings.ReplaceAll(c.text, " ", ""))):
			why = "That is the number of characters. Take the text apart into its words, and count those."
		case c.text == "Go is fun" && got == 2:
			why = "That is one too few. Three words have two gaps between them: count the words."
		case c.text == "" && got > 1:
			why = "An empty text has no words."
		case c.text == "" && got == 1:
			why = "An empty text has no words, but strings.Split still gives one empty piece."
		case c.text == "  lots   of   spaces  " && got > 3:
			why = "Several spaces in a row are one gap, not several words."
		case c.want == 4 && got != 0:
			why = "Tabs (\\t) and new lines (\\n) separate words too."
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Right with many spaces, with tabs and new lines, and for an empty text.")
}
