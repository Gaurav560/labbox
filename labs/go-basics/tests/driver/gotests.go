package main

import (
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	testLine = regexp.MustCompile(`(?m)^\s*(\w+_test\.go:\d+: .*)$`)
	testFunc = regexp.MustCompile(`(?m)^func (\w+)\(\w+ \*testing\.T\)`)
)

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
		copyFile(path, filepath.Join(dir, name))
		files = append(files, path)
	}
	if len(files) == 0 {
		return fail("%s/%s is not in your workspace. Your tests for FormatETA go into that file.", c.dir, t.file), nil
	}
	copyFile(filepath.Join(tests, "eta", "eta.go"), filepath.Join(dir, "eta.go"))

	bin := filepath.Join(root, "eta.bin")
	if p := goTool(module, "test", "-c", "-vet=off", "-ldflags=-s -w", "-o", bin, "./"+c.dir); p.code != 0 {
		say("What go test says:", p.stdout+p.stderr)
		return fail("%s", explainCompile(c.dir, p.stdout+p.stderr)), nil
	}
	remarks := vet(module, "./"+c.dir)
	run := func(version string) process { return runProgram(dir, []string{"LABBOX_ETA=" + version}, bin) }

	p := run("right")
	switch out := p.stdout + p.stderr; {
	case strings.Contains(out, "no tests to run"):
		return fail("%s has no test yet. A test is a function with a name like TestFormatETA that takes t *testing.T.%s", t.file, notRun(files)), remarks
	case p.code == 0:
	case testLine.MatchString(p.stdout) && strings.Contains(testLine.FindString(p.stdout), "minutes cannot be negative"):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA: %s. For a negative number the right answer is an error, and this test takes the error for a failure. Give negative minutes a test function of their own, one that fails when there is no error.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	case testLine.MatchString(p.stdout):
		say("Your tests on the right FormatETA:", out)
		return fail("your tests do not pass on the right FormatETA, so one of them expects something wrong: %s. Work that answer out from the rules again.", testLine.FindStringSubmatch(p.stdout)[1]), remarks
	default:
		say("Your tests on the right FormatETA:", out)
		return fail("%s", explainCrash("eta/"+c.dir, "go test", p)), remarks
	}
	for _, broken := range []struct{ version, message string }{
		{"nopad", "your tests all pass, even on a broken FormatETA that forgets the zero in front of a single minute and says \"1 h 5 min\". Add a time a few minutes past the hour."},
		{"border", "your tests all pass, even on a broken FormatETA whose hours begin one minute too late. Which is the first number of minutes that must show hours? Your table needs exactly that one."},
		{"negative", "your tests all pass, even on a broken FormatETA that takes -1 minutes without an error. Add a test that a negative number gives an error."},
	} {
		if run(broken.version).code == 0 {
			return fail("%s", broken.message+notRun(files)), remarks
		}
	}
	return &result{passed: true, message: "Your tests pass on the right FormatETA, and they caught all three broken ones. That is what good tests do."}, remarks
}
