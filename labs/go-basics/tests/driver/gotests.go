package main

import (
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

var (
	testLine = regexp.MustCompile(`(?m)^\s*(\w+_test\.go:\d+: .*)$`)
	testFunc = regexp.MustCompile(`(?m)^func (\w+)\(\w+ \*testing\.T\)`)
)

var (
	reports  = regexp.MustCompile(`\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\(|\bpanic\(|// (?:Unordered o|O)utput:`)
	inQuotes = regexp.MustCompile("\"(?:\\\\.|[^\"\\\\\n])*\"|`[^`]*`")
	number   = regexp.MustCompile(`-?\b\d+\b`)
)

// code is what stands in the learner's test files, without texts in quotes.
func code(files []string) string {
	all := ""
	for _, path := range files {
		src, _ := os.ReadFile(path)
		all += inQuotes.ReplaceAllString(string(src), `""`) + "\n"
	}
	return all
}

// asks finds an input in the learner's tests that would show a mistake.
func asks(files []string, shows func(minutes int) bool) (int, bool) {
	for _, text := range number.FindAllString(code(files), -1) {
		if n, err := strconv.Atoi(text); err == nil && shows(n) {
			return n, true
		}
	}
	return 0, false
}

// notRun names a function in the learner's test files that looks like a test, but that go test never runs.
func notRun(files []string) string {
	for _, path := range files {
		src, _ := os.ReadFile(path)
		for _, m := range testFunc.FindAllStringSubmatch(string(src), -1) {
			if !strings.HasPrefix(m[1], "Test") {
				return " Go does not run " + m[1] + ": the name of a test begins with Test, with a capital T."
			}
		}
	}
	return ""
}

var gotAndWant = regexp.MustCompile(`= ("[^"]*").*want ("[^"]*")`)

// sameTexts says whether a test complains about an answer that is the one it wants.
func sameTexts(line string) bool {
	m := gotAndWant.FindStringSubmatch(line)
	return m != nil && m[1] == m[2] && strings.Contains(line, "<nil>")
}

var failedTest = regexp.MustCompile(`(?m)^--- FAIL: (\w+)`)

// failedOnes are the lines of the tests that failed.
func failedOnes(files []string, out string) []string {
	var bodies []string
	for _, m := range failedTest.FindAllStringSubmatch(out, -1) {
		_, body, _ := strings.Cut(code(files), "func "+m[1]+"(")
		body, _, _ = strings.Cut(body, "\n}")
		bodies = append(bodies, body)
	}
	return bodies
}

// turnedRound says whether a failed test asks for a negative number and complains when there is an error.
func turnedRound(files []string, out string) bool {
	return slices.ContainsFunc(failedOnes(files, out), func(body string) bool {
		return strings.Contains(body, "FormatETA(-") && strings.Contains(body, "err != nil")
	})
}

// forgetsError says whether a failed test asks only for a negative number and throws the error away.
func forgetsError(files []string, out string) bool {
	return slices.ContainsFunc(failedOnes(files, out), func(body string) bool {
		return strings.Contains(body, ", _ := FormatETA(-") && strings.Count(body, "FormatETA(") == strings.Count(body, "FormatETA(-")
	})
}

var judged = regexp.MustCompile(`(?m)^func (FormatETA|NextStop)\(`)

// withHelpers puts the learner's other code beside their tests: a Promise function from the end of the chapter, for example.
// FormatETA and NextStop stay ours, so theirs get another name. It says whether there was any such file.
func withHelpers(c chapter, dir string) bool {
	files, _ := filepath.Glob(filepath.Join(workspace, c.dir, "*.go"))
	found := false
	for _, path := range files {
		name := filepath.Base(path)
		if pkg, ignored := kind(path); strings.HasSuffix(name, "_test.go") || ignored || pkg != c.pkg {
			continue
		}
		src, _ := os.ReadFile(path)
		os.WriteFile(filepath.Join(dir, name), judged.ReplaceAll(src, []byte("func labbox$1(")), 0o644)
		found = true
	}
	copyFile(filepath.Join(tests, "eta", "eta.go"), filepath.Join(dir, "labbox_eta.go"))
	return found
}

// testETA runs the learner's own tests (chapter 17) four times: on the right FormatETA, where they must pass, and on
// three broken ones, where they must fail. The code they test is ours (tests/eta), so only their tests count here.
func testETA(c chapter, t task) (*result, []remark) {
	module := filepath.Join(root, "eta") // a module of its own, with the same names as the learner's
	dir := filepath.Join(module, c.dir)
	os.MkdirAll(dir, 0o755)
	copyFile(filepath.Join(root, "go.mod"), filepath.Join(module, "go.mod"))
	all, _ := filepath.Glob(filepath.Join(workspace, c.dir, "*_test.go"))
	var files []string
	for _, path := range all {
		name := filepath.Base(path)
		if src, _ := os.ReadFile(path); name == "stops_test.go" && !strings.Contains(string(src), "FormatETA(") {
			continue // the tests of the other task, unless the learner has added some for FormatETA there
		}
		if pkg, _ := kind(path); pkg != "" && pkg != c.pkg && pkg != c.pkg+"_test" {
			return fail("%s begins with \"package %s\". It has to be \"package %s\", like the file with the function that it tests.", name, pkg, c.pkg), nil
		}
		copyFile(path, filepath.Join(dir, name))
		files = append(files, path)
	}
	if len(files) == 0 {
		return fail("%s/%s is not in your workspace. Your tests for FormatETA go into that file.", c.dir, t.file), nil
	}
	copyFile(filepath.Join(tests, "eta", "eta.go"), filepath.Join(dir, "eta.go"))

	bin := filepath.Join(root, "eta.bin")
	build := func() process {
		return goTool(module, "test", "-c", "-vet=off", "-ldflags=-s -w", "-o", bin, "./"+c.dir)
	}
	p := build()
	if p.code != 0 && strings.Contains(p.stdout+p.stderr, "undefined: ") && withHelpers(c, dir) && build().code == 0 {
		p.code = 0 // the tests use more of the learner's own code than FormatETA
	}
	if p.code != 0 {
		say("What go test says:", p.stdout+p.stderr)
		return fail("%s", explainCompile(c.dir, p.stdout+p.stderr)), nil
	}
	remarks := vet(module, "./"+c.dir)
	run := func(version string) process { return runProgram(dir, []string{"LABBOX_ETA=" + version}, bin) }

	p = run("right")
	switch out := p.stdout + p.stderr; {
	case strings.Contains(out, "no tests to run"):
		return fail("%s has no test yet. A test is a function with a name like TestFormatETA that takes t *testing.T.%s", t.file, notRun(files)), remarks
	case p.code == 0:
	case testLine.MatchString(p.stdout) && strings.Contains(testLine.FindString(p.stdout), "minutes cannot be negative"):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA: %s. For a negative number the right answer is an error, and this test takes the error for a failure. Give negative minutes a test function of their own, one that fails when there is no error.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	case testLine.MatchString(p.stdout) && sameTexts(testLine.FindString(p.stdout)):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA: %s. What came back is exactly what the test wants, and still it complains. So the comparison is the wrong way round: complain when the two differ, with !=.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	case testLine.MatchString(p.stdout) && turnedRound(files, p.stdout):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA: %s. For a negative number it gives an error, and that is right. So the test has to complain when err is nil: err == nil, and not err != nil.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	case testLine.MatchString(p.stdout) && forgetsError(files, p.stdout):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA: %s. For a negative number it gives back an empty text and an error. So look at the second result: a test for a negative number complains when that one is nil.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	case testLine.MatchString(p.stdout):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA, so one of them expects something wrong: %s. Work that answer out from the rules again.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	default:
		say("Your tests on the right FormatETA:", out)
		return fail("%s", explainCrash("eta/"+c.dir, "go test", p)), remarks
	}
	if !reports.MatchString(code(files)) {
		return fail("none of your tests can ever fail. A test compares, and reports a difference with t.Error, t.Errorf or t.Fatal.%s", notRun(files)), remarks
	}
	const compare = "Does the test compare what comes back with the text you want, and call t.Errorf when the two differ?"
	for _, broken := range []struct {
		version, message, add string
		shows                 func(minutes int) bool // would this input show the mistake?
		look                  string                 // when such an input is there already
	}{
		{"nopad", "forgets the zero in front of a single minute and says \"1 h 5 min\"", "Add a time a few minutes past the hour.",
			func(m int) bool { return m >= 60 && m%60 < 10 }, compare},
		{"border", "begins its hours one minute too late", "Which is the first number of minutes that must show hours? Your table needs exactly that one.",
			func(m int) bool { return m == 60 }, compare},
		{"negative", "takes negative minutes without an error", "Add a test that a negative number gives an error.",
			func(m int) bool { return m < 0 }, "That test has to fail when err is nil: look at err itself, not only at the text."},
	} {
		if run(broken.version).code != 0 {
			continue
		}
		hint := broken.add
		if m, asked := asks(files, broken.shows); asked && notRun(files) == "" {
			hint = fmt.Sprintf("You do ask for %d minutes. %s", m, broken.look)
			if strings.Contains(code(files), ".Skip") {
				hint = "One of your tests calls t.Skip. There the test ends, before it has looked at anything."
			}
		}
		return fail("your tests all pass, even on a broken FormatETA that %s. %s%s", broken.message, hint, notRun(files)), remarks
	}
	return &result{passed: true, message: "Your tests pass on the right FormatETA, and they caught all three broken ones. That is what good tests do."}, remarks
}
