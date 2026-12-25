package main

import (
	"errors"
	"fmt"
	"io/fs"
	"maps"
	"os"
	"slices"
	"strings"

	report "labbox/lab/18-capstone"
	"labbox/lab/check/kit"
)

const header = "id,depot,weight_kg,minutes\n"

func depot_report() {
	read := func(name, rows string) report.Report {
		kit.Call("DepotReport for %s", name)
		os.WriteFile("d.csv", []byte(header+rows), 0o644)
		r, err := report.DepotReport("d.csv")
		if err != nil {
			kit.Fail("nil", err, "for %s, DepotReport gave the error %q, but the file can be read, so the error should be nil.", name, err)
		}
		return r
	}

	five := read("the five lines in Guess first", "P-1,Pune,4,30\nP-2,,3,20\nP-3,Goa,x,10\nP-4,Goa,6,50\n")
	for _, c := range []struct {
		field     string
		got, want any
	}{{"Delivered", five.Delivered, 2}, {"TotalKg", five.TotalKg, 10}, {"AvgMins", five.AvgMins, 40.0}} {
		if c.got != c.want {
			kit.Fail(c.want, c.got, "for the five lines in Guess first, %s is %v, but it should be %v. Only the rows P-1 and P-4 are good.", c.field, c.got, c.want)
		}
	}
	if want := map[string]int{"Pune": 4, "Goa": 6}; !maps.Equal(five.PerDepot, want) {
		kit.Fail(want, five.PerDepot, "for the five lines in Guess first, PerDepot is %v, but it should be %v.", five.PerDepot, want)
	}
	if !slices.Equal(five.BadLines, []int{3, 4}) {
		kit.Fail("[3 4]", five.BadLines, "for the five lines in Guess first, BadLines is %v, but it should be [3 4]: line 3 has no depot, and line 4 has the weight x. The header is line 1.", five.BadLines)
	}

	blank := read("a file with a blank line before a bad row", "\nP-1,Pune,2,10\nP-2,Pune,2,\n")
	if !slices.Equal(blank.BadLines, []int{4}) {
		why := "A blank line is not a bad line, but it still counts as a line."
		if len(blank.BadLines) == 0 {
			why = "The row on line 4 has nothing after its last comma. So its minutes are not a number, and that makes it a bad line."
		}
		kit.Fail("[4]", blank.BadLines, "for a file with a blank line before a bad row, BadLines is %v, but it should be [4]. %s", blank.BadLines, why)
	}

	// 10.666... has to go up: here a cut-off number, an int division and a whole number all look different
	average := read("three rows of 10, 11 and 11 minutes", "P-1,Pune,2,10\nP-2,Pune,3,11\nP-3,Goa,4,11\n")
	if average.AvgMins != 10.7 {
		why := ""
		switch got := average.AvgMins; {
		case got == 10:
			why = "Two ints divide without a fraction. Turn both into float64 before you divide."
		case got == 11:
			why = "That is rounded to a whole number. The report wants one decimal."
		case got > 10.66 && got < 10.67:
			why = "Round it to one decimal."
		case got > 10.59 && got < 10.61:
			why = "The exact average is 10.666..., and the rest was cut off there. math.Round goes to the nearest number, and that is up."
		}
		kit.Fail(10.7, average.AvgMins, "for three rows of 10, 11 and 11 minutes, AvgMins is %v, but it should be 10.7. %s", average.AvgMins, why)
	}
	if want := map[string]int{"Pune": 5, "Goa": 4}; !maps.Equal(average.PerDepot, want) {
		why := "A depot gets the kilograms of all its rows: += adds to what is there, and = puts the new number in its place."
		if average.PerDepot["Pune"] > 5 {
			why = "Something is left in it from the file before. Make a new map in every call, inside the function."
		}
		kit.Fail(want, average.PerDepot, "for the rows Pune 2 kg, Pune 3 kg and Goa 4 kg, PerDepot is %v, but it should be %v. %s", average.PerDepot, want, why)
	}

	both := read("two rows with two faults each", "P-1,,x,10\nP-2,Goa,x,y\nP-3,Pune,2,10\n")
	if !slices.Equal(both.BadLines, []int{2, 3}) {
		kit.Fail("[2 3]", both.BadLines, "for a file where line 2 has no depot and the weight x, and line 3 has the weight x and the minutes y, BadLines is %v, but it should be [2 3]. Two things are wrong in each line, but a line is noted once. Then the loop goes on with the next one.", both.BadLines)
	}

	parts := read("a row with three values and a row with five", "P-1,Pune,2\nP-2,Pune,2,10,late\nP-3,Pune,2,10\n")
	if !slices.Equal(parts.BadLines, []int{2, 3}) || parts.Delivered != 1 {
		kit.Fail("1 delivered, bad lines [2 3]", fmt.Sprintf("%d delivered, bad lines %v", parts.Delivered, parts.BadLines), "a row with three values and a row with five are both bad lines: a good row has exactly four.")
	}

	empty := read("a file with only the header", "")
	switch {
	case empty.Delivered != 0 || empty.TotalKg != 0 || empty.AvgMins != 0:
		kit.Fail("0 delivered, 0 kg, 0 minutes", fmt.Sprintf("%d delivered, %d kg, %v minutes", empty.Delivered, empty.TotalKg, empty.AvgMins), "a file with only the header has no deliveries, so all three numbers should be 0. Dividing by 0 deliveries gives no number (NaN).")
	case empty.PerDepot == nil:
		kit.Fail("an empty map", "nil", "for a file with only the header, PerDepot is nil, but it should be an empty map.")
	case empty.BadLines == nil:
		kit.Fail("an empty slice", "nil", "for a file with only the header, BadLines is nil, but it should be an empty slice, []int{}.")
	}

	kit.Call("DepotReport for a file with a very long line")
	os.WriteFile("d.csv", []byte(header+"P-1,Pune,2,10\n"+strings.Repeat("P", 70000)+",Pune,2,10\nP-3,Pune,2,10\n"), 0o644)
	if r, err := report.DepotReport("d.csv"); err == nil && r.Delivered != 3 {
		kit.Fail("an error, or all 3 rows", fmt.Sprintf("%d delivered and no error", r.Delivered), "in a file with a line of 70,000 letters, the scanner stops at that line. DepotReport says %d delivered instead of 3, and gives no error, so nobody would notice. Ask scanner.Err() after the loop.", r.Delivered)
	}

	call := kit.Call("DepotReport(\"missing.csv\")")
	_, err := report.DepotReport("missing.csv")
	if err == nil {
		kit.Fail("an error", "nil", "%s gave no error, but there is no such file. Give back the error from opening it.", call)
	}
	if said := err.Error(); !errors.Is(err, fs.ErrNotExist) && !strings.Contains(said, "no such file") && !strings.Contains(said, "missing.csv") {
		kit.Fail("open missing.csv: no such file or directory", said, "%s gave the error %q, and nobody can guess from it that the file is not there. os.Open says so in its error: look at that one right after opening, and give it back.", call, said)
	}
	kit.Pass("A true report from a messy file: the right totals and line numbers, nothing nil, and no problem hidden from the caller.")
}
