package main

import (
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"

	"labbox/lab/check/kit"
)

// ---------- chapter 1: programs of one file ----------

func helloParcel(c chapter, t task) (*result, []remark) {
	return checkProgram(c, t, "Hello! I am Parcel.\nI will track your deliveries.\n",
		"parcel.go runs, but it prints nothing yet. Between the { and the } of main, write one fmt.Println line for each line of text, and import \"fmt\" above main, as first.go does.",
		"Parcel said its first words. package main, import \"fmt\" and func main: every Go program you write from now on starts like this.")
}

func fixFirstErrors(c chapter, t task) (*result, []remark) {
	return checkProgram(c, t, "Parcel is starting...\nReady to track your deliveries.\nParcels on the van: 12\n",
		"fixme.go runs, but it prints nothing. Keep its three fmt.Println lines.",
		"Go is happy: every import and every variable in the file is used, and the three lines are right.")
}

// checkProgram compiles and runs one file, and compares what it prints with want.
func checkProgram(c chapter, t task, want, empty, praise string) (*result, []remark) {
	from := filepath.Join(workspace, c.dir, t.file)
	if _, err := os.Stat(from); err != nil {
		return fail("%s/%s is not in your workspace. Check reads your answer from that file.", c.dir, t.file), nil
	}
	if pkg, _ := kind(from); pkg != "" && pkg != "main" {
		return fail("%s begins with \"package %s\". Only \"package main\" can be run, so write that.", t.file, pkg), nil
	}
	dir := filepath.Join(root, c.dir)
	copyFile(from, filepath.Join(dir, t.file))
	bin := filepath.Join(root, t.id+".bin")
	if p := goTool(dir, "build", "-ldflags=-s -w", "-o", bin, t.file); p.code != 0 {
		say("What go run "+t.file+" says:", p.stdout+p.stderr)
		return fail("%s", explainCompile(c.dir, p.stdout+p.stderr)), nil
	}
	p := runProgram(dir, nil, bin)
	if p.stdout+p.stderr != "" {
		say("What "+t.file+" printed:", p.stdout+p.stderr)
	}
	remarks := vet(dir, t.file)
	switch problem := difference(want, p.stdout); {
	case p.code != 0:
		return fail("%s", explainCrash(c.dir, t.file, p)), remarks
	case problem == "":
		return &result{passed: true, message: praise}, remarks
	case strings.TrimSpace(p.stdout) == "" && strings.TrimSpace(p.stderr) != "" && usesStderr(from):
		return fail("%s writes to os.Stderr, the way for messages about errors. Write to the normal output: fmt.Println.", t.file), remarks
	case strings.TrimSpace(p.stdout) == "" && strings.TrimSpace(p.stderr) != "":
		return fail("%s prints with println, a small tool of Go for quick tries. It writes to the error output, not to the normal one. Write fmt.Println instead (and import \"fmt\").", t.file), remarks
	case strings.TrimSpace(p.stdout) == "":
		return fail("%s", empty), remarks
	default:
		return fail("%s runs, but %s", t.file, problem).boxes(onScreen(want), onScreen(p.stdout)), remarks
	}
}

func usesStderr(path string) bool {
	src, _ := os.ReadFile(path)
	return strings.Contains(string(src), "os.Stderr")
}

// onScreen is a program's output as the learner sees it: spaces at the end of a line and empty lines at the end of the
// output cannot be seen, so they do not count.
func onScreen(out string) string {
	lines := strings.Split(out, "\n")
	for i := range lines {
		lines[i] = strings.TrimRight(lines[i], " \t\r")
	}
	return strings.TrimRight(strings.Join(lines, "\n"), "\n")
}

// difference says which line of a program's output is not what it should be. "" when all are right.
func difference(want, got string) string {
	w, g := strings.Split(onScreen(want), "\n"), strings.Split(onScreen(got), "\n")
	for i := range g {
		if len(g) > len(w) && slices.Equal(slices.Delete(slices.Clone(g), i, i+1), w) {
			if g[i] == "" {
				return fmt.Sprintf("line %d is empty, and that is a line too many.", i+1)
			}
			return fmt.Sprintf("it prints a line too many: %s If that line is left from trying things out, delete it.", quoted(g[i]))
		}
	}
	if len(g) < len(w) && withoutSpaces(g) == withoutSpaces(w) {
		came := "one line"
		if len(g) > 1 {
			came = fmt.Sprintf("%d lines", len(g))
		}
		return fmt.Sprintf("all the words come out on %s, and there should be %d. fmt.Println ends its line by itself. fmt.Print and fmt.Printf need a \\n for that.", came, len(w))
	}
	for i := range w {
		if len(g) == len(w)-1 && slices.Equal(slices.Delete(slices.Clone(w), i, i+1), g) {
			return fmt.Sprintf("line %d is missing. It should be %s", i+1, quoted(w[i]))
		}
	}
	for i, line := range w {
		if i >= len(g) {
			return fmt.Sprintf("line %d is missing. It should be %s", i+1, quoted(line))
		}
		if g[i] != line {
			return fmt.Sprintf("line %d is %s It should be %s%s", i+1, quoted(g[i]), quoted(line), kit.Differ(line, g[i]))
		}
	}
	if len(g) > len(w) {
		return fmt.Sprintf("after line %d it prints more: %s", len(w), quoted(g[len(w)]))
	}
	return ""
}

func withoutSpaces(lines []string) string {
	return strings.Join(strings.Fields(strings.Join(lines, " ")), "")
}

// quoted ends a sentence with a text in quotes, and with one full stop, not two.
func quoted(text string) string {
	if strings.HasSuffix(text, ".") {
		return fmt.Sprintf("%q", text)
	}
	return fmt.Sprintf("%q.", text)
}

// ---------- chapter 15: the command-line program ----------

// crashed says whether a program was stopped by Go, by Check or by the system, and did not end by itself.
func (p process) crashed() bool {
	return p.tooLong || p.killed || strings.Contains(p.stderr, "panic: ") || strings.Contains(p.stderr, "fatal error: ")
}

// saidFirst is the first line that a program printed, in quotes.
func saidFirst(p process) string {
	if strings.TrimSpace(p.stderr+p.stdout) == "" {
		return "nothing"
	}
	return fmt.Sprintf("%q", firstLine(p.stderr+p.stdout))
}

// whyItGaveUp helps when the tool ended with an exit code although its file is there. right: it printed the right lines.
func whyItGaveUp(p process, right bool) string {
	switch said := firstLine(p.stderr + p.stdout); {
	case right:
		return "The lines are right, so let main end by itself. Then the exit code is 0."
	case strings.TrimSpace(p.stderr+p.stdout) == "":
		return "Print the error before you call os.Exit, and you see the reason."
	case strings.HasPrefix(said, "flag provided but not defined"):
		return "The first text in flag.Int is the name of the flag, and it has to be \"top\"."
	case strings.HasSuffix(said, "File not found:"), strings.Contains(said, "open : "):
		return "The path in it is empty: flag.Arg(0) knows the file only after flag.Parse()."
	case strings.HasPrefix(said, "File not found: ") && !strings.Contains(said, "month.csv"):
		return "That is another file. The path that the user typed is in flag.Arg(0)."
	case said == "File not found: month.csv":
		return "The message names the right file. Does ReadTotals get the same path, or a fixed name?"
	}
	return "What it says there is the place to look."
}

const expensesFile = "date,category,amount\n2026-03-01,rent,18000\n2026-03-02,food,120\n2026-03-03,shopping,799\n2026-03-03,food,abc\n" +
	"2026-03-04,travel,60\n2026-03-05,food,80.5\n2026-03-06,fun,350\n"

func summaryCLI(c chapter, t task) (*result, []remark) {
	if _, err := os.Stat(filepath.Join(workspace, c.dir, t.file)); err != nil {
		return fail("%s/%s is not in your workspace. Check reads your answer from that file.", c.dir, t.file), nil
	}
	bin := filepath.Join(root, "summary.bin")
	if p := goTool(root, "build", "-ldflags=-s -w", "-o", bin, "./"+c.dir+"/summary"); p.code != 0 {
		say("What go run ./summary says:", p.stdout+p.stderr)
		return fail("%s", explainCompile(c.dir, p.stdout+p.stderr)), nil
	}
	remarks := vet(root, "./"+c.dir+"/summary")
	dir := filepath.Join(root, "files")
	os.MkdirAll(dir, 0o755)
	os.WriteFile(filepath.Join(dir, "month.csv"), []byte(expensesFile), 0o644)

	for _, try := range []struct {
		args string
		want string
		why  string
	}{
		{"-top 2 month.csv", "rent: 18000.00\nshopping: 799.00", "The two biggest categories come first, biggest first."},
		{"month.csv", "rent: 18000.00\nshopping: 799.00\nfun: 350.00", "Without -top it shows three."},
		{"-top 10 month.csv", "rent: 18000.00\nshopping: 799.00\nfun: 350.00\nfood: 200.50\ntravel: 60.00", "The file has only five categories, so it shows all five."},
	} {
		p := runProgram(dir, nil, bin, strings.Fields(try.args)...)
		call := "summary " + try.args
		if p.stdout+p.stderr != "" {
			say("What "+call+" printed:", p.stdout+p.stderr)
		}
		problem := difference(try.want, p.stdout)
		switch {
		case p.code != 0 && !p.crashed():
			return fail("%s ended with exit code %d, although month.csv is there. It printed %s. %s", call, p.code, saidFirst(p), whyItGaveUp(p, problem == "")), remarks
		case p.code != 0:
			return fail("%s", explainCrash(c.dir, call, p)), remarks
		case strings.TrimSpace(p.stdout) == "":
			return fail("%s printed nothing. It should print the top categories, one on each line. %s", call, try.why).boxes(try.want, ""), remarks
		case problem != "":
			return fail("%s runs, but %s %s", call, problem, try.why).boxes(try.want, onScreen(p.stdout)), remarks
		}
	}

	p := runProgram(dir, nil, bin, "missing.csv")
	const call, want = "summary missing.csv", "File not found: missing.csv"
	if p.stdout+p.stderr != "" {
		say("What "+call+" printed:", p.stdout+p.stderr)
	}
	switch {
	case p.crashed():
		return fail("%s A missing file should give one friendly line instead.", explainCrash(c.dir, call, p)), remarks
	case strings.Contains(p.stderr, want) && p.code == 1:
	case strings.Contains(p.stderr, want):
		return fail("%s prints the right message, but it ends with exit code %d. It should end with code 1, so that other programs can see it failed: os.Exit(1).", call, p.code).boxes("exit code 1", fmt.Sprintf("exit code %d", p.code)), remarks
	case strings.Contains(p.stdout, want):
		return fail("%s prints the right message, but to the normal output. Messages about errors go to os.Stderr: fmt.Fprintf(os.Stderr, ...) or fmt.Fprintln(os.Stderr, ...).", call), remarks
	default:
		return fail("%s printed %s and ended with exit code %d. It should print the line %q to os.Stderr and end with exit code 1.%s", call, saidFirst(p), p.code, want, kit.Differ(want, firstLine(p.stderr+p.stdout))).boxes(want+" (exit code 1)", fmt.Sprintf("%s (exit code %d)", strings.TrimSpace(p.stderr+p.stdout), p.code)), remarks
	}
	tip := ""
	if lines := strings.Split(strings.TrimSpace(p.stderr), "\n"); len(lines) > 1 {
		tip = fmt.Sprintf(" One idea: for the missing file it also prints %s. The person who made a typo needs only the friendly line.", quoted(lines[len(lines)-1]))
	}
	return &result{passed: true, message: "A real command-line tool: the flag works, the output is clean, and a missing file gets one friendly line and exit code 1." + tip}, remarks
}
