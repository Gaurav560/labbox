package main

import "time"

// A task is checked in one of two ways: by calling the learner's function (tests/chapters/<package>/<task id>.go), or,
// for whole programs and for the learner's own tests, by a function of this driver.
type task struct {
	id    string
	calls string                                      // what Check calls, as the starter declares it
	own   own                                         // what Check calls too, and what the starter does not have
	check func(c chapter, t task) (*result, []remark) // nil: call the function
	file  string                                      // for whole programs and tests: the learner's file
	uses  string                                      // another task of the chapter that this one builds on
	// How long the check may take when it asks for more than the usual time (kit.Patience): a little more than that.
	patience time.Duration
}

// own is a function or a method that the learner writes from its first line on. As long as it is not there, a stand-in
// takes its place, so Check can judge everything that comes before it, and then says what is missing.
type own struct {
	decl    string // as the learner should write it: "HoursAndMinutes(total int) (int, int)"
	missing string // what Check says when it wants to call it and it is not there
}

type chapter struct {
	id    string
	dir   string // its folder in the workspace
	pkg   string // the package in that folder ("" when the files are programs of their own)
	file  string // where the learner writes
	tasks []task
}

var chapters = []chapter{
	{"hello-go", "01-hello-go", "", "", []task{
		{id: "hello_parcel", check: helloParcel, file: "parcel.go"},
		{id: "fix_first_errors", check: fixFirstErrors, file: "fixme.go"}}},
	{"01-first-program", "02-functions", "hello", "hello.go", []task{
		{id: "greeting", calls: "Greeting(name string) string"},
		{id: "total_minutes", calls: "TotalMinutes(hours, minutes int) int", own: own{"HoursAndMinutes(total int) (int, int)",
			"TotalMinutes is right. Now the way back: hello.go has no function HoursAndMinutes yet. Write it under TotalMinutes, with a func line of its own."}}}},
	{"02-numbers-and-text", "03-numbers-and-text", "numbers", "numbers.go", []task{
		{id: "percent", calls: "Percent(scored, total int) float64"},
		{id: "format_rupees", calls: "FormatRupees(paise int) string"}}},
	{"03-decisions", "04-decisions", "decisions", "decisions.go", []task{
		{id: "grade", calls: "Grade(marks int) string"},
		{id: "leap_year", calls: "IsLeapYear(year int) bool"}}},
	{"04-loops", "05-loops", "loops", "loops.go", []task{
		{id: "sum_to", calls: "SumTo(n int) int"},
		{id: "count_vowels", calls: "CountVowels(text string) int"}}},
	{"finding-bugs", "06-finding-bugs", "van", "van.go", []task{
		{id: "fix_total_weight", calls: "TotalWeight(weights []int) int"},
		{id: "fix_can_load", calls: "CanLoad(count, limit int) bool"}}},
	{"01-slices-and-errors", "07-slices-and-errors", "till", "till.go", []task{
		{id: "total", calls: "Total(prices []int) int"},
		{id: "parse_amount", calls: "ParseAmount(text string) (int, error)"}}},
	{"06-strings", "08-strings", "words", "words.go", []task{
		{id: "count_words", calls: "CountWords(text string) int"},
		{id: "clean_name", calls: "CleanName(raw string) string"}}},
	{"07-more-slices", "09-more-slices", "slicetools", "slicetools.go", []task{
		{id: "top_n", calls: "TopN(numbers []int, n int) []int"},
		{id: "unique", calls: "Unique(items []string) []string"}}},
	{"02-maps-and-structs", "10-maps-and-structs", "orders", "orders.go", []task{
		{id: "count_by_item", calls: "CountByItem(orders []Order) map[string]int"},
		{id: "busiest", calls: "Busiest(orders []Order) string"}}},
	{"11-pointers", "11-pointers", "wallet", "wallet.go", []task{
		{id: "deposit", calls: "Deposit(amount int)"},
		{id: "swap", calls: "Swap(a, b *int)"}}},
	{"09-methods-and-interfaces", "12-methods-and-interfaces", "shapes", "shapes.go", []task{
		{id: "areas", calls: "Area() float64", own: own{"(c Circle) Area() float64",
			"Rect is right. Circle has no method Area yet, so it is not a Shape. Write the whole method: func, a receiver of type Circle, the name, the brackets and the type of the result."}},
		{id: "total_area", calls: "TotalArea(shapes []Shape) float64", own: own{"(c Circle) Area() float64",
			"TotalArea met a Circle, and Circle has no method Area yet. That is your other task in this file. Finish it first."}}}},
	{"10-errors-in-depth", "13-errors-in-depth", "bank", "bank.go", []task{
		{id: "withdraw", calls: "Withdraw(balance, amount int) (int, error)"},
		{id: "parse_age", calls: "ParseAge(text string) (int, error)"}}},
	{"packages-and-json", "14-packages-and-json", "manifest", "manifest.go", []task{
		{id: "save_manifest", calls: "SaveManifest(van string, parcels []Parcel) ([]byte, error)"},
		{id: "load_manifest", calls: "LoadManifest(data []byte) ([]Parcel, error)"}}},
	{"12-files-and-cli", "15-files-and-cli", "expenses", "expenses.go", []task{
		{id: "read_totals", calls: "ReadTotals(path string) (map[string]float64, error)"},
		{id: "summary_cli", check: summaryCLI, file: "summary/main.go", uses: "read_totals"}}},
	{"13-goroutines", "16-goroutines", "concurrent", "concurrent.go", []task{
		{id: "fetch_all", calls: "FetchAll(items []string, fetch func(string) string) []string"},
		{id: "word_counts", calls: "CountWords(texts []string) map[string]int"},
		{id: "ask_all", calls: "AskAll(ctx context.Context, vans []string, phones int, ask func(van string) string) []string", file: "phones.go", patience: 45 * time.Second}}},
	{"testing", "17-testing", "eta", "stops.go", []task{
		{id: "fix_next_stop", calls: "NextStop(index, count int) int"},
		{id: "test_eta", check: testETA, file: "eta_test.go"}}},
	{"capstone", "18-capstone", "report", "report.go", []task{
		{id: "depot_report", calls: "DepotReport(path string) (Report, error)"},
		{id: "busiest_depot", calls: "BusiestDepot(r Report) string"}}},
}
