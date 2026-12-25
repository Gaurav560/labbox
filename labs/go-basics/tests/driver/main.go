// Check for one chapter of Go from zero. It
//
//  1. copies the learner's .go files into a scratch module,
//  2. compiles them together with the checks: only what the Go compiler refuses may fail a task here,
//  3. asks go vet for remarks: a remark is a friendly note under a result, never a reason to fail,
//  4. runs the check of each task in a process of its own, so a crash or an endless loop in one task says nothing about
//     the other.
package main

import (
	"cmp"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

const (
	root      = "/tmp/labbox" // the scratch module (run_checks.sh makes it)
	workspace = "/check/workspace"
	tests     = "/check/tests"
)

type result struct {
	passed    bool
	message   string
	want, got *string
}

func fail(format string, args ...any) *result {
	return &result{message: fmt.Sprintf(format, args...)}
}

func (r *result) boxes(want, got string) *result {
	r.want, r.got = &want, &got
	return r
}

func main() {
	only := os.Getenv("LABBOX_CHAPTER")
	copyFolders()
	for _, c := range chapters {
		if only == "" || only == c.id {
			c.run()
		}
	}
}

func (c chapter) run() {
	results := map[string]*result{}
	var remarks []remark
	defer func() { c.print(results, remarks) }()

	if st, err := os.Stat(filepath.Join(workspace, c.dir)); err != nil || !st.IsDir() {
		c.failAll(results, "the folder %s is not in your workspace. If you moved or renamed it, bring it back to /workspace/%s.", c.dir, c.dir)
		return
	}
	if c.pkg != "" {
		if problem := c.wrongPackage(); problem != "" {
			c.failAll(results, "%s", problem)
			return
		}
		if c.checkFunctions(results) {
			remarks = append(remarks, vet(root, "./"+c.dir)...)
		}
		remarks = append(remarks, c.strays()...)
	}
	for _, t := range c.tasks {
		if t.check != nil {
			r, more := t.check(c, t)
			if first := results[t.uses]; !r.passed && first != nil && !first.passed && first.message != r.message {
				r.message += " (It builds on your other task of this chapter, which is not right yet. Finish that one first.)"
			}
			results[t.id] = r
			remarks = append(remarks, more...)
		}
	}
}

func (c chapter) failAll(results map[string]*result, format string, args ...any) {
	for _, t := range c.tasks {
		results[t.id] = fail(format, args...)
	}
}

// ---------- the learner's files ----------

var (
	packageLine = regexp.MustCompile(`(?m)^package\s+(\w+)`)
	ignoreLine  = regexp.MustCompile(`(?m)^//go:build\s+ignore\s*$`)
	chapterDir  = regexp.MustCompile(`^\d\d\w?-`)
)

// kind reads the head of a .go file: its package, and whether "//go:build ignore" hides it from the folder's package.
func kind(path string) (pkg string, ignored bool) {
	src, _ := os.ReadFile(path)
	at := packageLine.FindSubmatchIndex(src)
	if at == nil {
		return "", false // no package line: the compiler will say so
	}
	return string(src[at[2]:at[3]]), ignoreLine.Match(src[:at[0]])
}

// copyFolders copies the .go files of every chapter folder (an answer may import an earlier chapter), without tests.
func copyFolders() {
	folders, _ := os.ReadDir(workspace)
	for _, f := range folders {
		if !f.IsDir() || !chapterDir.MatchString(f.Name()) {
			continue
		}
		top := filepath.Join(workspace, f.Name())
		filepath.WalkDir(top, func(path string, d fs.DirEntry, err error) error {
			if err != nil {
				return nil
			}
			if d.IsDir() || !strings.HasSuffix(path, ".go") || strings.HasSuffix(path, "_test.go") {
				return nil
			}
			if filepath.Dir(path) == top {
				pkg, ignored := kind(path)
				if ignored || pkg != "" && pkg != packageOf(f.Name()) {
					return nil // a program of its own: see strays
				}
			}
			rel, _ := filepath.Rel(workspace, path)
			copyFile(path, filepath.Join(root, rel))
			return nil
		})
	}
}

func packageOf(dir string) string {
	for _, c := range chapters {
		if c.dir == dir {
			return c.pkg
		}
	}
	return ""
}

func copyFile(from, to string) {
	data, err := os.ReadFile(from)
	if err == nil {
		os.MkdirAll(filepath.Dir(to), 0o755)
		os.WriteFile(to, data, 0o644)
	}
}

// wrongPackage says why the learner's file cannot be used as the chapter's package at all. "" when it can.
func (c chapter) wrongPackage() string {
	path := filepath.Join(workspace, c.dir, c.file)
	if _, err := os.Stat(path); err != nil {
		if inPackage, _ := filepath.Glob(filepath.Join(root, c.dir, "*.go")); len(inPackage) > 0 {
			return "" // the answer is in another file of the same package: that is allowed
		}
		return fmt.Sprintf("%s/%s is not in your workspace. Check reads your answer from that file.", c.dir, c.file)
	}
	return c.notInPackage(c.file)
}

// notInPackage says why the functions of this file are hidden from Check. "" when they are not.
func (c chapter) notInPackage(file string) string {
	pkg, ignored := kind(filepath.Join(workspace, c.dir, file))
	if pkg != "" && pkg != c.pkg {
		return fmt.Sprintf("%s begins with \"package %s\", but it must stay \"package %s\": other programs and Check find your functions by that name.", file, pkg, c.pkg)
	}
	if ignored {
		return fmt.Sprintf("the line //go:build ignore at the top of %s hides the file from other programs and from Check. Delete that line.", file)
	}
	return ""
}

// noFile: a task whose function has a file of its own, and the file is gone. "" when it is there.
func (c chapter) noFile(t task) string {
	if _, err := os.Stat(filepath.Join(workspace, c.dir, t.file)); err == nil {
		return ""
	}
	name, _, _ := strings.Cut(t.calls, "(")
	return fmt.Sprintf("%s/%s is not in your workspace, and no other file there has a function %s. Make the file again. It begins with the line package %s, and the lesson shows the first line of the function.", c.dir, t.file, name, c.pkg)
}

// strays are files of the learner's own that belong to another package. Check leaves them out, but `go run` will not.
func (c chapter) strays() []remark {
	files, _ := filepath.Glob(filepath.Join(workspace, c.dir, "*.go"))
	for _, path := range files {
		name := filepath.Base(path)
		if slices.ContainsFunc(c.tasks, func(t task) bool { return t.file == name }) {
			continue // the task itself says it: see notInPackage
		}
		if pkg, ignored := kind(path); !ignored && pkg != "" && pkg != c.pkg && !strings.HasSuffix(name, "_test.go") {
			return []remark{{note: fmt.Sprintf("One more thing: %s in the same folder is package %s, and Go wants one package in a folder, so go run run.go will stop. Write //go:build ignore in the first line of %s, and leave the second line empty.", name, pkg, name)}}
		}
	}
	return nil
}

// ---------- calling the learner's functions ----------

// checkFunctions checks every task that is a function. It says whether the learner's code compiles.
func (c chapter) checkFunctions(results map[string]*result) bool {
	var calls []task
	for _, t := range c.tasks {
		if t.check == nil {
			calls = append(calls, t)
		}
	}
	bin, out := c.build(calls)
	if bin != "" {
		for _, t := range calls {
			results[t.id] = c.ask(bin, t)
		}
		return true
	}
	if problems := parse(out); len(problems) == 0 || !strings.HasPrefix(problems[0].file, "check/") {
		say("Go could not compile your code in "+c.dir+":", out)
		for _, t := range calls {
			results[t.id] = fail("%s", explainCompile(c.dir, out))
		}
		return false
	}
	// The learner's code compiles, but a function that Check calls has another name or other types, or it is not there yet.
	// Look at each task alone, so only the task that has the problem fails for it.
	for _, t := range calls {
		bin, out := c.build([]task{t})
		if bin == "" && t.own.isMissing(c, out) {
			standIn := filepath.Join(root, c.dir, "labbox_stand_in.go")
			os.WriteFile(standIn, []byte(t.own.standIn(c)), 0o644)
			bin, out = c.build([]task{t})
			os.Remove(standIn)
		}
		hidden := ""
		if bin == "" && t.file != "" {
			hidden = cmp.Or(c.noFile(t), c.notInPackage(t.file))
		}
		if bin != "" {
			results[t.id] = c.ask(bin, t)
		} else if hidden != "" {
			results[t.id] = fail("%s", hidden)
		} else {
			say("Check could not call your function:", out)
			results[t.id] = fail("%s", explainNames(c, t, out))
		}
	}
	return true
}

var declared = regexp.MustCompile(`^(?:\(\w+ (\w+)\) )?(\w+)\(`)

// parts gives the type a method belongs to ("" for a function) and the name.
func (o own) parts() (receiver, name string) {
	if m := declared.FindStringSubmatch(o.decl); m != nil {
		return m[1], m[2]
	}
	return "", ""
}

// isMissing says whether Go could not compile the check because this function or method is not there at all.
func (o own) isMissing(c chapter, out string) bool {
	receiver, name := o.parts()
	if name == "" {
		return false
	}
	if receiver == "" { // with a similar name in the package, Go adds: (but have HoursandMinutes)
		missing := "undefined: " + c.pkg + "." + name
		return strings.Contains(out, missing+"\n") || strings.Contains(out, missing+" (but have ")
	}
	return strings.Contains(out, c.pkg+"."+receiver+" does not implement") && strings.Contains(out, "(missing method "+name+")")
}

// standIn is a Go file with a function that only says what is missing.
func (o own) standIn(c chapter) string {
	return fmt.Sprintf("package %s\n\nimport \"labbox/lab/check/kit\"\n\nfunc %s {\n\tkit.Fail(nil, nil, \"%%s\", %q)\n\tpanic(\"\")\n}\n",
		c.pkg, o.decl, o.missing+c.nearly(o))
}

var anyFunc = regexp.MustCompile(`(?m)^func\s+(\([^)]*\)\s*)?(\w+)\(`)

// nearly says what the learner has written instead of the missing function: the name with a small letter, or a function
// where a method should be. "" when there is nothing like it.
func (c chapter) nearly(o own) string {
	receiver, name := o.parts()
	files, _ := filepath.Glob(filepath.Join(root, c.dir, "*.go"))
	for _, path := range files {
		src, _ := os.ReadFile(path)
		for _, m := range anyFunc.FindAllStringSubmatch(string(src), -1) {
			switch isMethod := m[1] != ""; {
			case m[2] == name && receiver != "" && !isMethod:
				return fmt.Sprintf(" (There is a function %s, but it has no receiver. The receiver goes in round brackets between func and the name.)", name)
			case m[2] != name && strings.EqualFold(m[2], name) && isMethod == (receiver != "") && strings.Contains(m[1], receiver):
				return fmt.Sprintf(" (You wrote %s. Go sees another name there: it must be %s, with the same capital letters.)", m[2], name)
			}
		}
	}
	return ""
}

// build compiles the checks of these tasks with the learner's package. It gives the program, or what Go said.
func (c chapter) build(tasks []task) (bin, out string) {
	dir := filepath.Join(root, "check", "run")
	os.RemoveAll(dir)
	list := ""
	for _, t := range tasks {
		copyFile(filepath.Join(tests, "chapters", c.pkg, t.id+".go"), filepath.Join(dir, t.id+".go"))
		list += fmt.Sprintf("\t\t%q: %s,\n", t.id, t.id)
	}
	main := "package main\n\nimport \"labbox/lab/check/kit\"\n\nfunc main() {\n\tkit.Run(map[string]func(){\n" + list + "\t})\n}\n"
	os.WriteFile(filepath.Join(dir, "main.go"), []byte(main), 0o644)
	bin = filepath.Join(root, "check.bin")
	p := goTool(root, "build", "-ldflags=-s -w", "-o", bin, "./check/run")
	if p.code != 0 {
		return "", p.stdout + p.stderr
	}
	return bin, ""
}

// What a function gives back when the learner has not given it an answer yet.
var nothing = map[string]bool{"": true, "0": true, "0 0": true, "false": true, "[]": true, "map[]": true, "nil": true}

// ask runs one task's check. It answers through a file, so nothing the learner prints can get in the way.
func (c chapter) ask(bin string, t task) *result {
	file := filepath.Join(root, t.id+".json")
	p := runFor(max(stopAfter, t.patience), filepath.Join(root, "work"), []string{"LABBOX_RESULT=" + file}, bin, t.id)
	name, _, _ := strings.Cut(t.calls, "(")
	if p.stdout != "" {
		say("What your code printed while Check called "+name+":", p.stdout)
	}
	if data, err := os.ReadFile(file); err == nil {
		var r struct {
			Passed           bool
			Message          string
			Expected, Actual *string
		}
		if json.Unmarshal(data, &r) == nil {
			if p.stderr != "" {
				say("What your code printed with println while Check called "+name+":", p.stderr)
			}
			printed := strings.Split(onScreen(p.stdout), "\n")
			if !r.Passed && r.Expected != nil && (nothing[*r.Actual] && slices.Contains(printed, *r.Expected) || *r.Expected != "" && printed[len(printed)-1] == *r.Expected) {
				r.Message += " Your code printed the right answer, but it did not give it back: whoever calls a function gets only what comes after return."
			}
			return &result{r.Passed, r.Message, r.Expected, r.Actual}
		}
	}
	if p.stderr != "" {
		say("Where "+name+" stopped:", p.stderr)
	}
	call, err := os.ReadFile(file + ".call")
	if err != nil {
		return fail("%s", explainStart(c.dir, name, p)) // Check has not called anything yet
	}
	return fail("%s", explainCrash(c.dir, string(call), p))
}

// ---------- results ----------

const maxMessage = 500 // LabBox shows no more than this

func (c chapter) print(results map[string]*result, remarks []remark) {
	notes := map[string]string{}
	for _, r := range remarks {
		id := c.owner(r)
		if notes[id] == "" {
			text, harmless := r.text()
			notes[id] = " " + text
			if res := results[id]; harmless && res != nil && !res.passed {
				notes[id] += " (That is not why the task fails.)"
			}
		}
	}
	for _, t := range c.tasks {
		r := results[t.id]
		if r == nil {
			r = fail("Check did not reach this task. This is our mistake, not yours: press Check again, and tell us if it stays.")
		}
		message := r.message
		if !r.passed {
			message = "Not yet: " + message
		}
		message = shorten(message, maxMessage-len([]rune(notes[t.id]))) + notes[t.id]
		line := map[string]any{"task": t.id, "passed": r.passed, "message": message}
		if r.want != nil && r.got != nil {
			line["expected"], line["actual"] = *r.want, *r.got
		}
		data, _ := json.Marshal(line)
		fmt.Println("@@RESULT " + string(data))
	}
}

func shorten(text string, most int) string {
	if runes := []rune(text); len(runes) > most {
		return string(runes[:most-3]) + "..."
	}
	return text
}

// say prints something for the learner's Output tab. Every line is indented, so none can look like a result.
func say(title, text string) {
	const most = 1500
	text = strings.ReplaceAll(strings.TrimRight(text, "\n"), root+"/", "/workspace/")
	if len(text) > most {
		text = strings.ToValidUTF8(text[:most], "") + "\n... (and more)"
	}
	fmt.Println(title)
	for _, line := range strings.Split(text, "\n") {
		fmt.Println("  " + line)
	}
	fmt.Println()
}
