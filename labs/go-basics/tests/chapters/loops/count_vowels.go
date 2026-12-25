package main

import (
	"strings"

	loops "labbox/lab/05-loops"
	"labbox/lab/check/kit"
)

// lost says which vowels the learner's function never counts. "" when it counts all of them, or none.
func lost(body string) string {
	var names []string
	for _, v := range "aeiou" {
		if loops.CountVowels("x"+string(v)+"x") == 0 {
			names = append(names, string(v))
		}
	}
	switch {
	case len(names) == 0 || len(names) == 5:
		return ""
	case len(names) == 4 && strings.Contains(body, "case 'a':"):
		return "Only one of the vowels is counted. In Go a case does not run on into the next one: write all five into one case, with commas between them."
	case names[0] == "a" && len(names) == 1:
		return "The a is not counted. Its position in \"aeiou\" is 0, and 0 is a position too: only -1 means that a letter is not there."
	}
	return "Not counted: " + strings.Join(names, ", ") + "."
}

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
		why := kit.Remembers(func() any { return loops.CountVowels(c.text) })
		body := kit.Body("05-loops/loops.go", "CountVowels")
		switch hello := c.text == "Hello World"; {
		case why != "":
		case c.text == "AEIOU" && got == 0:
			why = "Capital letters count as vowels too: make each one small first, and use what ToLower gives back."
		case c.text == "rhythm":
			why = "The vowels are a, e, i, o and u. The y is none of them."
		case got == 0 && loops.CountVowels(strings.Repeat("b", 150)) > 0: // it found vowels among the positions 0 to 149
			why = "Your loop looks at the positions and not at the letters. With only one name, range gives the positions. Write two: for _, r := range text."
		case got == 0 && kit.Hidden(body) != "":
			why = kit.Hidden(body)
		case got == 0 && strings.Contains(body, "&&"):
			why = "No letter is an a and an e at the same time. Join the questions with ||, that means or."
		case hello && got == 0 && loops.CountVowels("a") == 1:
			why = "Only the beginning of the text is looked at. Does the function return inside the loop?"
		case hello && got == len(c.text):
			why = "That is the number of all characters. Add 1 only when the character is a vowel."
		case hello && got == len(c.text)-c.want:
			why = "Those are all the characters that are no vowels: the question is the wrong way round."
		case hello && got == 1:
			why = "Only the first vowel was counted. Does something end the loop there, a return or a break?"
		case hello && got == 2:
			why = "Every vowel counts each time it comes: the letter o stands there twice."
		default:
			why = lost(body)
		}
		kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
	}
	kit.Pass("Right for capital and small letters, for a word without any vowel, and for an empty text.")
}
