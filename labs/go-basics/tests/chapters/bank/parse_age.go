package main

import (
	"errors"
	"strconv"

	bank "labbox/lab/13-errors-in-depth"
	"labbox/lab/check/kit"
)

func parse_age() {
	for _, c := range []struct {
		text string
		want int
	}{{"42", 42}, {"17", 17}, {"0", 0}, {"150", 150}} {
		call := kit.Call("ParseAge(%q)", c.text)
		got, err := bank.ParseAge(c.text)
		if err != nil {
			kit.Fail(c.want, err, "%s gave the error %q, but %s is a good age: it should give %d and nil.", call, err, c.text, c.want)
		}
		if got != c.want {
			kit.Fail(c.want, got, "%s gave %d, but it should be %d.", call, got, c.want)
		}
	}

	call := kit.Call("ParseAge(%q)", "abc")
	got, err := bank.ParseAge("abc")
	var fromStrconv *strconv.NumError
	switch {
	case err == nil:
		kit.Fail("an error", got, "%s gave %d and no error, but abc is not a number.", call, got)
	case !errors.Is(err, strconv.ErrSyntax):
		kit.Fail("true", "false", "%s gives the error %q, but errors.Is(err, strconv.ErrSyntax) is false: the error from strconv is not inside. Wrap it with the verb %%w.", call, err)
	case !errors.As(err, &fromStrconv):
		kit.Fail("strconv's own error inside", err, "%s wraps strconv.ErrSyntax, but not the error that strconv.Atoi gave you. Wrap that one: it also knows which text was wrong.", call)
	}

	for _, c := range []struct{ text, why string }{
		{"-1", "Nobody is less than 0 years old."},
		{"151", "The task allows ages up to 150."},
		{"", "An empty text is not a number."},
		{"12.5", "It is not a whole number."},
	} {
		call := kit.Call("ParseAge(%q)", c.text)
		if got, err := bank.ParseAge(c.text); err == nil {
			kit.Fail("an error", got, "%s gave %d and no error. %s", call, got, c.why)
		}
	}
	kit.Pass("Right, and the error from strconv is still inside yours, so the caller can find it with errors.Is and errors.As.")
}
