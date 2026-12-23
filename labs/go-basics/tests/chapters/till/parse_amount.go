package main

import (
	till "labbox/lab/07-slices-and-errors"
	"labbox/lab/check/kit"
)

func parse_amount() {
	for _, c := range []struct {
		text string
		want int
	}{{"12.50", 1250}, {"7", 700}, {"0.05", 5}, {"120.00", 12000}} {
		call := kit.Call("ParseAmount(%q)", c.text)
		got, err := till.ParseAmount(c.text)
		if err != nil {
			kit.Fail(c.want, "the error: "+err.Error(), "%s gave the error %q, but it is a good amount: it should give %d and nil.", call, err, c.want)
		}
		if got != c.want {
			kit.Fail(c.want, got, "%s gave %d, but it should be %d.", call, got, c.want)
		}
	}
	for _, c := range []struct{ text, why string }{
		{"abc", "It is not a number."},
		{"", "An empty text is not an amount."},
		{"1.5", "After a dot there must be two digits: is this 5 paise or 50?"},
		{"12.505", "After a dot there must be exactly two digits."},
		{"-3", "An amount cannot be negative, but strconv.Atoi reads a minus sign happily."},
		{"1.ab", "The paise are not a number."},
		{"1.-5", "Look at the paise: strconv.Atoi reads \"-5\" happily, so 5 paise were taken away."},
		{"-0.50", "strconv.Atoi reads \"-0\" as 0, so the minus sign was lost. Look for a \"-\" in the text itself: strings.Contains."},
	} {
		call := kit.Call("ParseAmount(%q)", c.text)
		got, err := till.ParseAmount(c.text)
		if err == nil {
			kit.Fail("0 and an error", got, "%s gave %d and no error, but it should give 0 and an error. %s", call, got, c.why)
		}
		if got != 0 {
			kit.Fail("0 and an error", got, "%s gives an error, which is right, but it gives %d with it. Together with an error, give back 0.", call, got)
		}
	}
	kit.Pass("Every good amount is right to the paisa, and every bad one comes back as 0 and an error, never as wrong money.")
}
