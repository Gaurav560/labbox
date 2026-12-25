package main

import (
	"strings"
	"unicode/utf8"

	words "labbox/lab/08-strings"
	"labbox/lab/check/kit"
)

func clean_name() {
	for _, c := range [][2]string{{"  riya   SHARMA ", "Riya Sharma"}, {"ARJUN", "Arjun"}, {"meera\tnair", "Meera Nair"}, {"a b", "A B"}, {"   ", ""}, {"éLAN rao", "Élan Rao"}} {
		raw, want := c[0], c[1]
		call := kit.Call("CleanName(%q)", raw)
		got := words.CleanName(raw)
		if got == want {
			continue
		}
		why := kit.Differ(want, got)
		if !utf8.ValidString(got) || strings.ContainsRune(got, utf8.RuneError) {
			why = " The é was cut in half: it is one rune, but two bytes. Take the first letter from a []rune, as in the worked example."
		} else if raw == "  riya   SHARMA " && got == "riya SHARMA" {
			why = " The words came back as they were typed. The variable of a range loop is only a copy: put the tidy word back into the slice, at its position."
		} else if got == "élan Rao" {
			why = " A small é has a capital letter too. Take the first letter from a []rune, as in the worked example."
		} else if want == "" {
			why = " A name of only spaces has no words, so an empty text comes back."
		} else if strings.HasPrefix(got, "[") {
			why = " That is how Go prints a whole slice. strings.Join makes one text of it."
		} else if letters := len(strings.ReplaceAll(got, " ", "")); letters < len(strings.ReplaceAll(want, " ", "")) && strings.Contains(got, " ") {
			why = " Some letters are missing. Positions start at 0, so the rest of a word begins at 1: r[1:]."
		}
		kit.Fail(want, got, "%s gave %q, but it should be %q.%s", call, got, want, why)
	}
	kit.Pass("Tidy: no extra spaces, a capital letter at the start of every word, and Élan keeps his É.")
}
