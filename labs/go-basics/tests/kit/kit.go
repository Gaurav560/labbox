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
	"time"
)

// Result is what a check says about one task.
type Result struct {
	Passed   bool
	Message  string
	Expected *string
	Actual   *string
}

const (
	limit     = 10 * time.Second // the right answers need less than a thousandth of this
	maxMemory = 100 << 20        // and hardly any memory
)

// What the process ends with when the kit stops the learner's code (the driver knows these numbers).
const (
	ExitTooLong   = 97
	ExitTooMuch   = 98
	resultFileEnv = "LABBOX_RESULT"
)

// Run runs the check of the task named on the command line.
func Run(checks map[string]func()) {
	debug.SetMaxStack(32 << 20) // endless recursion ends quickly, long before the memory is full
	go watch()
	checks[os.Args[1]]()
	Fail(nil, nil, "Check itself stopped too early. Please tell us.") // every check ends with Pass or Fail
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
		if time.Since(start) > limit {
			code = ExitTooLong
		} else if heap[0].Value.Uint64() > maxMemory {
			code = ExitTooMuch
		}
		if code != 0 {
			trace := make([]byte, 1<<20)
			os.Stderr.Write(trace[:runtime.Stack(trace, true)])
			os.Exit(code)
		}
	}
}

// Differ says in a few words how two texts differ when the difference is hard to see. "" when it is easy to see.
func Differ(want, got string) string {
	squeeze := func(s string) string { return strings.Join(strings.Fields(s), "") }
	switch {
	case want == got:
		return ""
	case squeeze(want) == squeeze(got):
		return " Only the spaces are different."
	case strings.EqualFold(want, got):
		return " Only the capital letters are different."
	case strings.EqualFold(squeeze(want), squeeze(got)):
		return " Only spaces and capital letters are different."
	}
	return ""
}
