package main

import (
	"errors"
	"fmt"
	"strconv"
	"strings"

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
			why := ""
			if strings.Contains(err.Error(), "%!w(<nil>)") {
				why = " The error of strconv is nil here, so nothing went wrong. Is the question the wrong way round? err != nil means trouble."
			}
			kit.Fail(c.want, err, "%s gave the error %q, but %s is a good age: it should give %d and nil.%s", call, err, c.text, c.want, why)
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
		{"99999999999999999999", "This number does not fit into an int."},
	} {
		call := kit.Call("ParseAge(%q)", c.text)
		got, err := bank.ParseAge(c.text)
		switch {
		case err == nil && got == 0 && (c.text == "-1" || c.text == "151"):
			kit.Fail("an error", got, "%s gave 0 and no error. strconv.Atoi had no complaint about this number, so its error is nil. Make an error of your own here.", call)
		case err == nil:
			kit.Fail("an error", got, "%s gave %d and no error. %s", call, got, c.why)
		case strings.Contains(err.Error(), "%!w(<nil>)"):
			kit.Fail("an error of your own", err, "%s gives the error %q. There is nothing to wrap here: strconv.Atoi had no complaint, so its error is nil. Leave out the %%w, and say in your own words what is wrong with this age.", call, err)
		case got != 0:
			kit.Fail("0 and an error", fmt.Sprint(got, " and an error"), "%s gives an error, which is right, but it gives %d with it. Together with an error, give back 0, so that nobody goes on with a wrong age.", call, got)
		}
	}
	kit.Pass("Right, and the error from strconv is still inside yours, so the caller can find it with errors.Is and errors.As.")
}
