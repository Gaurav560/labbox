package words

import (
	"encoding/json"
	"fmt"
	"strings"
	"testing"
	"unicode/utf8"
)

// Hidden checks (LabBox). Each test reports with @@RESULT and never fails, so every task reports.
func report(task string, passed bool, message string, expected, actual any) {
	if !passed && message != "" {
		message = "Not yet: " + message // Content standard: calm, never blaming
	}
	r := map[string]any{"task": task, "passed": passed, "message": message}
	if expected != nil {
		r["expected"], r["actual"] = fmt.Sprint(expected), fmt.Sprint(actual)
	}
	b, _ := json.Marshal(r)
	fmt.Println("@@RESULT " + string(b))
}

func guard(task string) {
	if p := recover(); p != nil {
		report(task, false, fmt.Sprintf("your code panicked: %v", p), nil, nil)
	}
}

func TestLabboxCheckCleanName(t *testing.T) {
	defer guard("clean_name")
	cases := [][2]string{{"  riya   SHARMA ", "Riya Sharma"}, {"ARJUN", "Arjun"}, {"   ", ""}, {"meera\tnair", "Meera Nair"}, {"a b", "A B"}, {"éLAN rao", "Élan Rao"}}
	for _, c := range cases {
		in, want := c[0], c[1]
		if got := CleanName(in); got != want {
			msg := fmt.Sprintf("CleanName(%q) returned %q", in, got)
			if !utf8.ValidString(got) || strings.ContainsRune(got, utf8.RuneError) {
				msg += ". The é was cut in half: cut a word by runes, not bytes ([]rune, as in the worked example)."
			}
			report("clean_name", false, msg, want, got)
			return
		}
	}
	report("clean_name", true, "Tidy: strings.Fields, runes for the first letter and strings.Join did it, even for Élan.", nil, nil)
}

func TestLabboxCheckCountWords(t *testing.T) {
	defer guard("count_words")
	cases := map[string]int{"Go is fun": 3, "  lots   of   spaces  ": 3, "": 0, "hello, world": 2, "tab\tand\nnew line": 4}
	for in, want := range cases {
		if got := CountWords(in); got != want {
			report("count_words", false, fmt.Sprintf("CountWords(%q) returned %d", in, got), want, got)
			return
		}
	}
	report("count_words", true, "Correct even with tabs and new lines: strings.Fields does the hard part.", nil, nil)
}
