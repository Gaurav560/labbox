// Package kit is what the check of every task uses: it says how the task went, and it stops code that never ends.
// The driver (tests/driver) starts one process for each task and turns what it finds into the learner's message.
package kit

import (
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"runtime/debug"
	"runtime/metrics"
	"strings"
	"sync/atomic"
	"time"
	"unicode"
)

// Result is what a check says about one task.
type Result struct {
	Passed   bool
	Message  string
	Expected *string
	Actual   *string
}

const (
	usual     = 10 * time.Second // the right answers need less than a thousandth of this
	maxMemory = 100 << 20        // and hardly any memory
)

var limit atomic.Int64 // how long the learner's code may run: the usual time, or what Patience says

// What the process ends with when the kit stops the learner's code (the driver knows these numbers).
const (
	ExitTooLong   = 97
	ExitTooMuch   = 98
	resultFileEnv = "LABBOX_RESULT"
)

// Run runs the check of the task named on the command line.
func Run(checks map[string]func()) {
	limit.Store(int64(usual))
	debug.SetMaxStack(32 << 20) // endless recursion ends quickly, long before the memory is full
	go watch()
	checks[os.Args[1]]()
	Fail(nil, nil, "Check itself stopped too early. Please tell us.") // every check ends with Pass or Fail
}

// Patience gives the check of a task more time than usual. (The driver has to wait longer than this: task.patience.)
func Patience(d time.Duration) {
	limit.Store(int64(d))
}

// Call notes what Check is about to ask, so that a crash can be told with it: "SumTo(5) stopped with a panic".
func Call(format string, args ...any) string {
	call := fmt.Sprintf(format, args...)
	os.WriteFile(os.Getenv(resultFileEnv)+".call", []byte(call), 0o644)
	return call
}

// Pass ends the check: the task is done.
func Pass(message string) {
	finish(Result{Passed: true, Message: message})
}

// Fail ends the check: the task is not done yet. want and got fill the boxes "Expected" and "Got"; nil leaves them out.
func Fail(want, got any, format string, args ...any) {
	r := Result{Message: strings.TrimSpace(fmt.Sprintf(format, args...))}
	if want != nil {
		w, g := fmt.Sprint(want), fmt.Sprint(got)
		r.Expected, r.Actual = &w, &g
	}
	finish(r)
}

func finish(r Result) {
	data, _ := json.Marshal(r)
	os.WriteFile(os.Getenv(resultFileEnv), data, 0o644)
	os.Exit(0)
}

// watch stops the process when the learner's code runs too long or takes too much memory, and prints where every
// goroutine is at that moment.
func watch() {
	start := time.Now()
	heap := []metrics.Sample{{Name: "/memory/classes/heap/objects:bytes"}}
	for {
		time.Sleep(25 * time.Millisecond)
		metrics.Read(heap)
		code := 0
		if time.Since(start) > time.Duration(limit.Load()) {
			code = ExitTooLong
		} else if heap[0].Value.Uint64() > maxMemory {
			code = ExitTooMuch
		}
		if code != 0 {
			stop(code, time.Since(start))
		}
	}
}

// Stuck ends the check of code that will never come back, because everybody in it waits for somebody else. after is how
// long nothing has moved. The driver names the line where it waits.
func Stuck(after time.Duration) {
	stop(ExitTooLong, after)
}

func stop(code int, after time.Duration) {
	fmt.Fprintf(os.Stderr, "stopped after %d seconds\n\n", int(after.Seconds()))
	trace := make([]byte, 1<<20)
	os.Stderr.Write(trace[:runtime.Stack(trace, true)])
	os.Exit(code)
}

// Differ says in a few words how two texts differ when the difference is hard to see. "" when it is easy to see.
func Differ(want, got string) string {
	squeeze := func(s string) string { return strings.Join(strings.Fields(s), "") }
	switch {
	case want == got:
		return ""
	case strings.TrimRight(got, "\n") == want:
		return " There is a new line at the end that does not belong there. (Println and Sprintln add one.)"
	case squeeze(want) == squeeze(got):
		return " Only the spaces are different."
	case strings.EqualFold(want, got):
		return " Only the capital letters are different."
	case strings.EqualFold(squeeze(want), squeeze(got)):
		return " Only spaces and capital letters are different."
	case letters(want) != "" && letters(want) == letters(got):
		return " The letters and digits are right. Compare the other signs, one by one."
	}
	return ""
}

func letters(s string) string {
	return strings.Map(func(r rune) rune {
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			return r
		}
		return -1
	}, s)
}

// Remembers asks the learner's function the same thing twice. When the answers differ, a variable outside of the function
// keeps something from one call to the next, and that is worth a hint. "" when there is nothing to say.
func Remembers(ask func() any) string {
	if fmt.Sprint(ask()) == fmt.Sprint(ask()) {
		return ""
	}
	return "Asked the same thing twice, the function gives two different answers: a variable outside of it still holds what the call before left there. Make that variable inside the function."
}

// Body is what stands in the learner's function, without comments, for a slip that one can only see there. path is the
// file from the workspace's folder. "" when the function is not in that file.
func Body(path, function string) string {
	src, _ := os.ReadFile("/tmp/labbox/" + path)
	body, inside := "", false
	for _, line := range strings.Split(string(src), "\n") {
		inside = inside || strings.HasPrefix(line, "func ") && strings.Contains(line, function+"(")
		if !inside {
			continue
		}
		code, _, _ := strings.Cut(line, "//")
		body += code + "\n"
		if strings.HasPrefix(line, "}") {
			break
		}
	}
	return body
}

// MadeTwice is a variable that a function makes with := a second time, inside a loop: the second one hides the first. ""
// when there is none.
func MadeTwice(body string) string {
	made := map[string]bool{}
	for _, line := range strings.Split(body, "\n") {
		name, _, found := strings.Cut(strings.TrimSpace(line), " := ")
		if !found || strings.Contains(name, " ") { // "for i := 0" makes a new i each time, and that is fine
			continue
		}
		if made[name] {
			return name
		}
		made[name] = true
	}
	return ""
}

// Hidden is the hint for MadeTwice. "" when there is no such variable.
func Hidden(body string) string {
	name := MadeTwice(body)
	if name == "" {
		return ""
	}
	return fmt.Sprintf("There are two variables called %s: the := inside the loop makes a new one in every round, and it is gone at the closing brace. Write %s = or %s += there, and it changes the first one.", name, name, name)
}
