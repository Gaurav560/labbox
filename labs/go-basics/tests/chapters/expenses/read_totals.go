package main

import (
	"errors"
	"fmt"
	"io/fs"
	"maps"
	"os"
	"strings"

	expenses "labbox/lab/15-files-and-cli"
	"labbox/lab/check/kit"
)

func read_totals() {
	const head = "date,category,amount\n"
	for _, c := range []struct {
		name, rows string
		want       map[string]float64
		why        string
	}{
		{"three good rows", "2026-03-02,food,120\n2026-03-02,Travel,40.50\n2026-03-03,food,80\n", map[string]float64{"food": 200, "Travel": 40.5}, ""},
		{"a blank line and an amount that is not a number", "2026-03-02,food,120\n\n2026-03-04,food,abc\n2026-03-04,travel,\n2026-03-05,food,30\n", map[string]float64{"food": 150}, "Rows whose amount is missing or is not a number are skipped, and the reading goes on after them."},
		{"a row without a category", "2026-03-05,,350\n2026-03-05,food,60\n", map[string]float64{"food": 60}, "A row without a category is skipped."},
		{"a row with only two values", "2026-03-06,food\n2026-03-06,food,45\n", map[string]float64{"food": 45}, "A row with fewer than three values is skipped, and the reading goes on after it."},
		{"a category with a comma in it, in quotes", "2026-03-05,\"snacks, jelly\",30\n2026-03-06,\"snacks, jelly\",12.25\n", map[string]float64{"snacks, jelly": 42.25}, "The comma inside the quotes belongs to the name. encoding/csv knows that, strings.Split does not."},
		{"the amounts 0.1 and 0.2", "2026-03-07,food,0.1\n2026-03-08,food,0.2\n", map[string]float64{"food": 0.3}, "Round every total to 2 decimals at the end."},
		{"the amounts 8.2 and 0.1", "2026-03-07,food,8.2\n2026-03-08,food,0.1\n", map[string]float64{"food": 8.3}, "As floats, 8.2 and 0.1 make 8.299999999999999. math.Round goes to the nearest number, int(...) only cuts off."},
		{"nothing but the header", "", map[string]float64{}, ""},
	} {
		kit.Call("ReadTotals for a file with %s", c.name)
		os.WriteFile("month.csv", []byte(head+c.rows), 0o644)
		got, err := expenses.ReadTotals("month.csv")
		if err != nil && strings.Contains(err.Error(), "no such file") {
			kit.Fail(c.want, err, "Check gave ReadTotals the file month.csv, and it says %q. Open the file that comes in, path, not a fixed name.", err)
		}
		if err != nil {
			kit.Fail(c.want, err, "for a file with %s, ReadTotals gave the error %q, but it should give %v and nil. %s", c.name, err, c.want, c.why)
		}
		if !maps.Equal(got, c.want) {
			_, dates := got["2026-03-02"]
			_, small := got["travel"]
			switch first := c.want["Travel"] > 0; {
			case first && maps.Equal(got, map[string]float64{"food": 2, "Travel": 1}):
				c.why = "Those are the numbers of rows. Add up the amounts."
			case first && dates:
				c.why = "The keys are dates. The category is the second value of a row, row[1]."
			case first && small:
				c.why = "A category keeps its name as it is in the file, with its capital letters."
			case first && got["Travel"] == 41, first && got["Travel"] == 40:
				c.why = "The 50 paise are gone. Two decimals stay when you take the total times 100, then math.Round, and divide by 100."
			case first && got["food"] == 200:
				c.why = "40.50 is a good amount too: strconv.ParseFloat reads it, and strconv.Atoi does not."
			case first && got["food"] == 80:
				c.why = "Only the last food row is in the total: = puts a number in the place of the old one, and += adds it."
			case first && len(got) == 0:
				c.why = "None of the three rows got through: each of them has three values, a category and a good amount."
			}
			kit.Fail(c.want, got, "for a file with %s, ReadTotals gave %v, but it should be %v. %s", c.name, got, c.want, c.why)
		}
	}
	kit.Call("ReadTotals for a file with nothing but the header")
	os.WriteFile("month.csv", []byte(head), 0o644)
	if got, _ := expenses.ReadTotals("month.csv"); got == nil {
		kit.Fail("an empty map", "nil", "for a file with nothing but the header, ReadTotals gave nil, but it should be an empty map: whoever gets it may want to write into it, and writing into a nil map panics.")
	}
	kit.Call("ReadTotals for a file with a quote that is never closed")
	os.WriteFile("month.csv", []byte(head+"2026-03-05,food,60\n2026-03-06,\"snacks,30\n2026-03-07,food,45\n"), 0o644)
	if got, err := expenses.ReadTotals("month.csv"); err == nil {
		kit.Fail("an error", fmt.Sprint(got, " and nil"), "for a file with a quote that is never closed, ReadTotals gave %v and no error. The reader could not read the rest of the file, so this total is too small, and nobody would notice. Break only at io.EOF, and give every other error of Read back.", got)
	}

	call := kit.Call("ReadTotals(\"missing.csv\")")
	got, err := expenses.ReadTotals("missing.csv")
	if err == nil {
		kit.Fail("an error", got, "%s gave %v and no error, but there is no such file. Give back the error from opening it.", call, got)
	}
	if !errors.Is(err, fs.ErrNotExist) {
		kit.Fail("true", "false", "%s gives the error %q, but errors.Is(err, fs.ErrNotExist) is false. Give back the error from os.Open itself, or wrap it with %%w.", call, err)
	}
	kit.Pass("You read a messy file, quoted commas and all, every total has at most 2 decimals, and a missing file comes back as an error.")
}
