package main

import (
	till "labbox/lab/07-slices-and-errors"
	"labbox/lab/check/kit"
)

func parse_amount() {
	for _, c := range []struct {
		text string
		want int
	}{{"12.50", 1250}, {"7", 700}, {"0.05", 5}, {"120.00", 12000}, {"0.29", 29}} {
		call := kit.Call("ParseAmount(%q)", c.text)
		got, err := till.ParseAmount(c.text)
		if err != nil {
			kit.Fail(c.want, "the error: "+err.Error(), "%s gave the error %q, but it is a good amount: it should give %d and nil.", call, err, c.want)
		}
		if got != c.want {
			why := ""
			switch {
			case c.text == "12.50" && got == 62, c.text == "7" && got == 7:
				why = "One rupee is 100 paise, and the answer is in paise."
			case c.text == "12.50" && got == 50:
				why = "That is only what stands behind the dot. The rupees in front of it count too, 100 paise each."
			case c.text == "12.50" && (got == 12 || got == 1200):
				why = "That is only what stands in front of the dot. The paise behind it count too."
			case c.text == "0.29" && got == 28:
				why = "Is there a float64 in it? 0.29 * 100 is 28.999999999999996, and int() cuts that down to 28. Turn the two parts into whole numbers instead."
			}
			kit.Fail(c.want, got, "%s gave %d, but it should be %d. %s", call, got, c.want, why)
		}
	}
	for _, c := range []struct{ text, why string }{
		{"abc", "It is not a number."},
		{"", "An empty text is not an amount."},
		{"1.5", "After a dot there must be two digits: is this 5 paise or 50?"},
		{"12.505", "After a dot there must be exactly two digits."},
		{"12.", "There is a dot, and nothing behind it. After a dot there must be two digits."},
		{"1.20.30", "There are two dots in it. The first two parts look fine, but the text as a whole is no amount."},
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
