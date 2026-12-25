package main

import (
	"context"
	"fmt"
	"runtime"
	"slices"
	"strings"
	"sync"
	"time"

	concurrent "labbox/lab/16-goroutines"
	"labbox/lab/check/kit"
)

// vanCall is one call to a van. It goes on until Check ends it, so nothing here depends on how fast this computer is.
type vanCall struct {
	van string
	end chan struct{}
}

// office is the other end of the phones. It knows which calls are going on, and writes down what must not happen.
type office struct {
	sync.Mutex
	vans   []string
	phones int
	going  []*vanCall     // the calls that are going on now, the oldest first
	called map[string]int // how often each van was called
	most   int            // the most calls that ever went on at the same moment
	closed bool           // ctx is over
	late   []string       // the vans that were called after that
	before int            // the goroutines of this program before AskAll began
	back   chan struct{}  // closed when AskAll has come back
	got    []string       // and what it gave
}

func newOffice(vans, phones int) *office {
	o := &office{phones: phones, called: map[string]int{}, back: make(chan struct{}), before: runtime.NumGoroutine()}
	for i := range vans {
		o.vans = append(o.vans, fmt.Sprintf("V%d", i+1))
	}
	return o
}

func answerOf(van string) string { return van + " is fine" }

// ask is what AskAll calls: it comes back when Check ends the call.
func (o *office) ask(van string) string {
	c := &vanCall{van, make(chan struct{})}
	o.begin(c)
	<-c.end
	return answerOf(van)
}

func (o *office) begin(c *vanCall) {
	o.Lock()
	defer o.Unlock()
	o.called[c.van]++
	o.going = append(o.going, c)
	o.most = max(o.most, len(o.going))
	if o.closed {
		o.late = append(o.late, c.van)
	}
}

func (o *office) over(c *vanCall) {
	o.Lock()
	o.going = slices.DeleteFunc(o.going, func(other *vanCall) bool { return other == c })
	o.Unlock()
	close(c.end)
}

// endNewest ends the call that began last. So one phone gets all the short calls, and the others stay with their first van.
func (o *office) endNewest() {
	o.Lock()
	n := len(o.going)
	if n == 0 {
		o.Unlock()
		return
	}
	c := o.going[n-1]
	o.Unlock()
	o.over(c)
}

// open lets AskAll call the vans in a goroutine of its own.
func (o *office) open(ctx context.Context) {
	go func() {
		defer close(o.back)
		o.got = concurrent.AskAll(ctx, o.vans, o.phones, o.ask)
	}()
}

func (o *office) isBack() bool {
	select {
	case <-o.back:
		return true
	default:
		return false
	}
}

var traceRoom = make([]byte, 1<<20)

// nothingMoves says whether all goroutines wait for somebody else: none of them works, sleeps, or could go on.
func nothingMoves() bool {
	for _, one := range strings.Split(string(traceRoom[:runtime.Stack(traceRoom, true)]), "\n\n") {
		if strings.Contains(one, "main.nothingMoves(") || strings.Contains(one, "kit.watch(") {
			continue
		}
		_, state, _ := strings.Cut(one, "[")
		if !strings.HasPrefix(state, "chan ") && !strings.HasPrefix(state, "select") && !strings.HasPrefix(state, "sync.") && !strings.HasPrefix(state, "semacquire") {
			return false
		}
	}
	return true
}

// wait goes on when done says so and nothing moves any more (then nothing else will happen), or when it has become clear
// that done will never be true: nothing has moved for two seconds, or it has not happened in ten.
func wait(done func() bool) bool {
	begin, looks, quiet := time.Now(), 0, 0
	for {
		time.Sleep(time.Millisecond)
		looks++
		quiet++
		if !nothingMoves() {
			quiet = 0
		}
		waited := time.Since(begin)
		switch ok := done(); {
		case ok && (quiet >= 3 || looks >= 30 && waited > 100*time.Millisecond): // the second one is for an answer that asks again and again
			return true
		case !ok && (quiet >= 100 && waited > 2*time.Second || looks >= 100 && waited > 10*time.Second):
			return false
		}
	}
}

// settle waits until n calls are going on, and nobody begins another one. It gives the number there is.
func (o *office) settle(n int) int {
	now := 0
	wait(func() bool {
		o.Lock()
		defer o.Unlock()
		now = len(o.going)
		return now >= n || o.isBack()
	})
	return now
}

func (o *office) tooMany(call string) {
	o.Lock()
	most := o.most
	o.Unlock()
	if most <= o.phones {
		return
	}
	why := "Before a call begins, one of the phones has to be free."
	if most == len(o.vans) {
		why = "All the vans were called at once. Goroutines are cheap, but there are not that many phones."
	}
	kit.Fail(fmt.Sprintf("%d calls at the most", o.phones), fmt.Sprintf("%d calls", most), "%s: %d calls were going on at the same moment, with %d phones. %s", call, most, o.phones, why)
}

func calls(n int) string {
	if n == 1 {
		return "one call was"
	}
	return fmt.Sprintf("%d calls were", n)
}

// earlyBack: AskAll has come back although calls are still going on.
func (o *office) earlyBack(call string) {
	o.Lock()
	now := len(o.going)
	o.Unlock()
	if !o.isBack() || now == 0 {
		return
	}
	why := "Wait for all of them before you return."
	if o.closed {
		why = "ctx was over, so no other call may begin. But whoever is on the phone is still finished, and the answer counts."
	}
	kit.Fail("AskAll returns when no call is going on any more", fmt.Sprintf("it returned while %s still going on", calls(now)), "%s: it came back while %s still going on. %s", call, calls(now), why)
}

func (o *office) twice(call string) {
	o.Lock()
	defer o.Unlock()
	for _, van := range o.vans {
		if n := o.called[van]; n > 1 {
			kit.Fail("one call for each van", fmt.Sprintf("%d calls for %s", n, van), "%s: %s was called %d times. No van may be called twice. Do two goroutines take the same van?", call, van, n)
		}
	}
}

// home waits until AskAll is back, and looks at what it gave: an answer for every van that was called, in the order of the vans.
func (o *office) home(call string) {
	if begin := time.Now(); !wait(o.isBack) {
		kit.Stuck(time.Since(begin))
	}
	o.tooMany(call)
	o.twice(call)
	var want []string
	for _, van := range o.vans {
		if o.called[van] > 0 {
			want = append(want, answerOf(van))
		} else {
			want = append(want, "")
		}
	}
	switch got := o.got; {
	case slices.Equal(got, want):
	case len(got) != len(want):
		kit.Fail(show(want), show(got), "%s gave %d answers. There is one place for every van, so %d, also for a van that nobody called: its answer is \"\".", call, len(got), len(want))
	case slices.Equal(slices.Sorted(slices.Values(got)), slices.Sorted(slices.Values(want))):
		kit.Fail(show(want), show(got), "%s: all the answers are there, but not in the order of the vans. The answer of the first van must stand at place 0, whenever its call was over.", call)
	default:
		why := ""
		for i, van := range o.vans {
			switch {
			case got[i] == "" && want[i] != "":
				why = fmt.Sprintf(" %s was called, and its answer is not there.", van)
			case want[i] == "" && got[i] != "":
				why = fmt.Sprintf(" Nobody called %s, so its answer must be \"\", the empty text, and not %q.", van, got[i])
			default:
				continue
			}
			break
		}
		kit.Fail(show(want), show(got), "%s: the answers are not right yet.%s", call, why)
	}
	leftBehind(call, o.before)
}

// leftBehind: AskAll has come back, but not all of its goroutines have ended. before is how many there were at the start.
func leftBehind(call string, before int) {
	if wait(func() bool { return runtime.NumGoroutine() <= before }) {
		return
	}
	left := runtime.NumGoroutine() - before
	many := "one of its goroutines is still there"
	if left > 1 {
		many = fmt.Sprintf("%d of its goroutines are still there", left)
	}
	kit.Fail("no goroutine left behind", fmt.Sprintf("%d left behind", left), "%s has come back, but %s, waiting for ever%s. Who sends must be able to stop when nobody takes the values any more, and who receives must learn that no more will come.", call, many, waitingAt())
}

// waitingAt says on which line of the learner's a goroutine still waits: " on line 17 of phones.go". "" when there is none.
func waitingAt() string {
	for _, one := range strings.Split(string(traceRoom[:runtime.Stack(traceRoom, true)]), "\n\n") {
		if _, place, found := strings.Cut(one, "/16-goroutines/"); found {
			file, line, _ := strings.Cut(strings.Fields(place)[0], ":")
			return fmt.Sprintf(" on line %s of %s", line, file)
		}
	}
	return ""
}

func show(answers []string) string {
	if len(answers) > 12 {
		return fmt.Sprintf("%q and %d more", answers[:12], len(answers)-12)
	}
	return fmt.Sprintf("%q", answers)
}

// fullDay: ctx is never over, and every van gets its call.
func fullDay(vans, phones int) {
	o := newOffice(vans, phones)
	call := kit.Call("AskAll (%d vans, %d phones)", vans, phones)
	o.open(context.Background())
	for left := vans; left > 0; left-- {
		want := min(phones, left)
		now := o.settle(want)
		o.tooMany(call)
		o.twice(call)
		o.earlyBack(call)
		switch {
		case now == 0 && o.isBack() && left == vans:
			kit.Fail(fmt.Sprintf("%d vans called", vans), "no van called", "%s came back without a single call.", call)
		case now == 0 && o.isBack():
			kit.Fail(fmt.Sprintf("%d vans called", vans), fmt.Sprintf("%d vans called", vans-left), "%s came back, and %d of the %d vans were never called. (ctx was not over.)", call, left, vans)
		case now == 0: // everybody waits for somebody, and nobody is on the phone
			kit.Stuck(2 * time.Second)
		case now < want && left == vans:
			why := "One van after another is too slow: as long as vans are waiting, every phone is in use."
			if now > 1 {
				why = "As long as vans are waiting, every phone is in use."
			}
			kit.Fail(fmt.Sprintf("%d calls at the same moment", want), fmt.Sprint(now), "%s: only %s going on at the same moment. %s", call, calls(now), why)
		case now < want:
			kit.Fail(fmt.Sprintf("%d calls at the same moment", want), fmt.Sprint(now), "%s: a call was over, so a phone was free, and %d vans were still waiting. But nobody called the next one. Does a phone wait until the others are done, too, or has it a list of its own?", call, left-now)
		}
		o.endNewest()
	}
	o.home(call)
}

// closingTime: ctx is over while all the phones are in use and vans are waiting. No select can hide behind luck here: with 20
// phones it would have to pick the right case 20 times in a row.
func closingTime(vans, phones int) {
	o := newOffice(vans, phones)
	call := kit.Call("AskAll (%d vans, %d phones, ctx over after %d calls)", vans, phones, phones+1)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	o.open(ctx)
	o.settle(phones)
	o.endNewest()
	o.settle(phones)
	o.Lock()
	o.closed = true
	o.Unlock()
	cancel()
	o.settle(phones)
	o.earlyBack(call)
	for left := phones; left > 0; left-- {
		o.endNewest()
		o.settle(left - 1)
		o.tooLate(call)
		o.earlyBack(call)
	}
	o.home(call)
}

func (o *office) tooLate(call string) {
	o.Lock()
	defer o.Unlock()
	if len(o.late) == 0 {
		return
	}
	why := "Whoever takes the next van has to ask ctx.Err() first."
	if strings.Contains(kit.Body("16-goroutines/phones.go", "AskAll"), "select {") {
		why = "When several cases of a select are ready, Go picks one of them by chance, and that may be the next van. So ask ctx.Err() once more, right before the call."
	}
	kit.Fail("no call after ctx is over", o.late[0]+" was called", "%s: when ctx was over, it still called %s. %s", call, o.late[0], why)
}

// closedAlready: ctx is over before the first call. 200 times, because a select may be lucky.
func closedAlready() {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	call := kit.Call("AskAll (20 vans, 5 phones, ctx over before it began)")
	before := runtime.NumGoroutine()
	for range 200 {
		o := newOffice(20, 5)
		o.closed = true
		got := concurrent.AskAll(ctx, o.vans, 5, func(van string) string {
			o.begin(&vanCall{van: van})
			return answerOf(van)
		})
		o.tooLate(call)
		if len(got) != 20 || strings.Join(got, "") != "" {
			kit.Fail("20 times \"\"", show(got), "%s gave %d answers. There is one place for every van, so 20, and here all of them are \"\", because nobody was called.", call, len(got))
		}
	}
	leftBehind(call, before)
}

// busyDay: many short calls. Goroutines that share something without a lock get into each other's way here.
func busyDay() {
	call := kit.Call("AskAll (2000 vans, 8 phones)")
	for begin, round := time.Now(), 0; round == 0 || round < 5 && time.Since(begin) < 2*time.Second; round++ {
		o := newOffice(2000, 8)
		o.got = concurrent.AskAll(context.Background(), o.vans, 8, func(van string) string {
			c := &vanCall{van: van, end: make(chan struct{})}
			o.begin(c)
			runtime.Gosched()
			o.over(c)
			return answerOf(van)
		})
		close(o.back)
		for _, van := range o.vans {
			if o.called[van] == 0 {
				kit.Fail("2000 vans called", fmt.Sprintf("%d vans called", len(o.called)), "%s: %s was never called, and ctx was not over. Do two goroutines change the same variable at the same moment?", call, van)
			}
		}
		o.home(call)
	}
}

func ask_all() {
	kit.Patience(40 * time.Second)
	fullDay(8, 3)
	fullDay(3, 10)
	closingTime(8, 3)
	closingTime(40, 20)
	closedAlready()
	busyDay()
	call := kit.Call("AskAll (no vans, 3 phones)")
	if got := concurrent.AskAll(context.Background(), nil, 3, answerOf); len(got) != 0 {
		kit.Fail("[]", show(got), "%s gave %d answers, and there was nobody to call.", call, len(got))
	}
	kit.Pass("Never more calls than phones, no phone idle while a van was waiting, and no new call after closing time. The answers are in the order of the vans, and no goroutine is left behind.")
}
