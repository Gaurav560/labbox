package main

import (
	"strings"

	loops "labbox/lab/05-loops"
	"labbox/lab/check/kit"
)

func count_vowels() {
	for _, c := range []struct {
		text string
		want int
	}{{"Hello World", 3}, {"Go is fun", 3}, {"AEIOU", 5}, {"aeiou", 5}, {"rhythm", 0}, {"", 0}, {"a van in Goa", 5}} {
		call := kit.Call("CountVowels(%q)", c.text)
		got := loops.CountVowels(c.text)
		if got == c.want {
			continue
		}
		why := ""
		switch {
		case c.text == "AEIOU":
			why = "Capital letters count as vowels too."
		case got == 0 && loops.CountVowels(strings.Repeat("b", 150)) > 0: // it found vowels among the positions 0 to 149
			why = "Your loop looks at the positions and not at the letters. With only one name, range gives the positions. Write two: for _, r := range text."
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Right for capital and small letters, for a word without any vowel, and for an empty text.")
}
