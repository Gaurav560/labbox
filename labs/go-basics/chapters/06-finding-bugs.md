:::step{type=story title="A program that runs is not a program that is right"}
On 9 September 1947, the team running the Harvard Mark II, a room-sized computer built from thousands of **relays**
(small switches that click open and shut), traced a problem to relay number 70. Inside it they found a real moth.
They taped it into the logbook with the note "First actual case of bug being found." Engineers had already called
faults "bugs" for decades (Thomas Edison wrote about them in the 1870s), which is exactly why a real one was funny
enough to keep.

:::photo{src="/lesson-images/python/first-computer-bug-1947.webp" alt="A page of the Harvard Mark II logbook from 9 September 1947, with a moth taped to it and the note First actual case of bug being found" credit="U.S. Naval History and Heritage Command" license="Public domain" source="https://commons.wikimedia.org/wiki/File:First_Computer_Bug,_1947.jpg"}
The real page, 9 September 1947: the moth is still taped to it.
:::

Go catches a lot before your program even starts: wrong types, missing arguments, unused variables. But no compiler
can catch this kind: Parcel's `TotalWeight` compiles perfectly, runs without a panic, and says a van carries 19 kg when
it carries 23. Today you learn to hunt both kinds: the loud ones that panic, and the quiet ones that just lie.

:::mission
Read a real Go panic, then use labelled prints and tiny test programs to find and fix two quiet bugs.
:::
:::

:::step{type=try title="A panic two functions deep" file="06-finding-bugs/report.go" line="8-25"}
Open `report.go`. It reports the heaviest parcel in each van:

```go
func heaviest(weights []int) int {
	best := weights[0]
	for _, w := range weights {
		if w > best {
			best = w
		}
	}
	return best
}

func summary(van string, weights []int) string {
	return fmt.Sprintf("%s: heaviest parcel %d kg", van, heaviest(weights))
}
```

```bash run
cd /workspace/06-finding-bugs && go run report.go
```

```text
Morning van: heaviest parcel 12 kg
panic: runtime error: index out of range [0] with length 0

goroutine 1 [running]:
main.heaviest(...)
	/workspace/06-finding-bugs/report.go:9
main.summary({0x49cd3b?, 0x220d01404030?}, {0x220d0145ee70?, 0x1?, 0x1?})
	/workspace/06-finding-bugs/report.go:19 +0xb1
main.main()
	/workspace/06-finding-bugs/report.go:24 +0x9f
exit status 2
```

The morning van worked. The evening van, with no parcels at all (`[]int{}` is an empty slice), panicked. Everything
under the `panic:` line is a **stack trace**: the list of function calls that were still waiting for an answer when
things went wrong. It is called a stack because each call sits on top of the one that made it, like plates.

Three things in it look strange the first time:

- `main.heaviest(...)` has dots instead of values. Go had **inlined** this small function: it copied its code
  straight into `summary` to save a call, so there are no separate values to show.
- `{0x49cd3b?, ...}` after `main.summary` are the values the call was given, written in **hexadecimal** (base 16,
  digits 0 to 9 then a to f, marked by `0x`). A string or a slice is passed as a few numbers, such as where its data
  sits in memory and its length. The `?` means Go is not sure they are still accurate. Ignore them: most of them change
  from run to run, so yours will differ from these. The file and line numbers are what you need.
- `+0xb1` and `+0x9f` are positions inside the compiled code, as in chapter 1. Ignore them too.
:::

:::step{type=concept title="Read a panic from the top" file="06-finding-bugs/report.go" line="8-25"}
Press Play and read this one the way Go developers do:

:::diagram{name="go-panic-trace"}
The panic line says what went wrong; the first function listed is where; the ones below are how the program got there.
:::

Read the trace from the top: the first function listed is the newest call, the one that was running when it broke.
Each function name is followed, on the next line, by its file and line:

| Listed | Function | File and line | What it was doing |
|---|---|---|---|
| 1st (newest) | `main.heaviest` | `report.go:9` | `best := weights[0]`: the panic happened here |
| 2nd | `main.summary` | `report.go:19` | waiting for `heaviest(weights)` |
| 3rd (oldest) | `main.main` | `report.go:24` | waiting for `summary("Evening van", ...)` |

Told in the order things happened: `main` (line 24) called `summary("Evening van", ...)`; `summary` (line 19) called
`heaviest` with an empty slice; and `heaviest` (line 9) asked for `weights[0]`, the first parcel of none. (`main.` in
front of each name is the package name, as in `fmt.Println`.)

The fix is a decision about empty vans: what is the heaviest parcel of no parcels? Here we decide 0. One `if` at the
top of `heaviest`, before line 9:

```go
if len(weights) == 0 {
	return 0
}
```

We tried it and ran the file again: both lines printed, the second one `Evening van: heaviest parcel 0 kg`. (This
file is only for practice; Check does not look at it.)
:::

:::step{type=try title="Now the quiet kind" file="06-finding-bugs/van.go" line="4-19"}
Open `van.go`. Its two functions belong to a package, so a tiny program, `ask.go`, calls them with small questions:

```bash run
cd /workspace/06-finding-bugs && go run ask.go
```

```text
19
0
true
```

No panic. But the van's parcels weigh 4 + 12 + 7 = **23** kg, not 19. A van with a single 4 kg parcel weighs **0**? And
`CanLoad(10, 10)` says `true`: a van already holding 10 parcels, with room for 10, can take one more? That breaks
Parcel's own rule. Nothing crashed, because nothing is wrong with the types. The logic is wrong.

Each output line answers one line of `ask.go`: line 13 asked `TotalWeight([]int{4, 12, 7})`, line 14 asked
`TotalWeight([]int{4})`, and line 15 asked `CanLoad(10, 10)`.

`ask.go` is the Go way to "ask a function a question". Python and Node have an interactive prompt where you type one
line and see its answer; Go has none built in, but a five-line program and `go run` take about a second. Small,
sharp inputs, like a single parcel, make bugs obvious: with one 4 kg parcel, the right answer is plainly 4.

These are the three kinds of problem you now know, side by side:

| Kind | When you find out | What you see | Example |
|---|---|---|---|
| compile error | before anything runs | `./file.go:line:col: message` | chapter 1's unused import |
| panic | while it runs, loudly | `panic: ...` and a stack trace | the empty evening van |
| logic bug | only if you check the answer | a wrong value, and nothing else | 19 kg instead of 23 |

The logic bug is the worst kind: nothing tells you. The only defence is knowing the right answer for a few inputs,
and checking. Both bugs of `van.go` are yours to find. First, let me show you how the hunt goes, on a third one.
:::

:::step{type=example title="Worked example: make the invisible visible" file="06-finding-bugs/lightest.go" line="8-20"}
Open `lightest.go`. It should find the lightest parcel of three, and it has a quiet bug of its own:

```go
func lightest(weights []int) int {
	best := 0
	for _, w := range weights {
		if w < best {
			best = w
		}
	}
	return best
}

func main() {
	fmt.Println("lightest parcel:", lightest([]int{4, 12, 7}), "kg")
}
```

```bash run
cd /workspace/06-finding-bugs && go run lightest.go
```

```text
lightest parcel: 0 kg
```

Perhaps you see the reason already. Follow the hunt anyway: it works in the same four moves when a function is too long
to understand at a glance.

**1. What did you expect, and what came?** The parcels weigh 4, 12 and 7 kg, so the answer should be 4. It is 0. That
is a clue already: no parcel weighs 0 kg, so this number did not come from the list.

**2. Make the invisible visible.** A bug lives in values you cannot see: the variables inside a function while it runs.
The simplest debugging tool in the world is still a print. Add one line in the editor, as the first line inside the
loop (above the `if` in line 11):

```go
fmt.Println("w =", w, "best =", best)
```

Run it again, with the same command. Every lap now tells you what it sees:

```text
w = 4 best = 0
w = 12 best = 0
w = 7 best = 0
lightest parcel: 0 kg
```

The labels (`"w ="`) matter. A screen full of bare numbers would only be the next puzzle.

**3. Say your theory in one sentence.** Read down the right side: `best` never changes. Why not? It starts at 0, and
the `if` replaces it only by something smaller. No parcel weighs less than 0 kg. So the theory is: *`best` starts with
a number that no parcel can beat.*

**4. Change one thing, and run again.** `best` should start with a real parcel, the first one, as in `heaviest`. In line
9, write `best := weights[0]`:

```text
w = 4 best = 4
w = 12 best = 4
w = 7 best = 4
lightest parcel: 4 kg
```

The theory was right. Had the answer still been wrong, you would have learned something too, and gone back to move 2.
Change only one thing at a time: after three changes at once you do not know which of them helped.

At the end, delete the print. (`lightest.go` is only for practice; Check does not look at it.)

One more thing for `van.go`: it has no imports yet, so add `import "fmt"` under `package van` while you debug, and remove
it again with your print. When we removed only the print, Go stopped with `"fmt" imported and not used` (chapter 1's
rule). And for structs (chapter 10) there is `fmt.Printf("%+v\n", parcel)`, which prints every field with its name.
:::

:::step{type=predict title="Guess first"}
:::question
A loop should visit every parcel of `[]int{5, 8, 2, 9}`. A print in the loop shows `i = 0`, `i = 1`, `i = 2`, and then
the loop is over. Which parcel is missing?
:::
- [ ] The first one, 5
- [ ] None, all four were visited
- [x] The last one, 9
:::explain
Positions start at 0, so four parcels stand at the positions 0, 1, 2 and 3. The loop never came to position 3. With a
print inside the loop you do not have to guess such a thing: you read it.
:::
:::

:::step{type=task task=fix_total_weight title="Your turn: the total that forgets a parcel" file="06-finding-bugs/van.go" line="4-12"}
`TotalWeight` in `van.go` should add up the weights of all parcels: `TotalWeight([]int{4, 12, 7})` must give `23`, a van
with a single parcel of 4 kg weighs `4`, and an empty van weighs `0`. One parcel is always missing. Find out which one,
and why.

Go through the four moves of the worked example:

1. Expected 23, got 19. What does the difference tell you?
2. Put a labelled print into the loop. Which position does the loop visit in each lap, and which weight does it find
   there?
3. Say in one sentence what is wrong.
4. Change that one thing and run again.

```bash run
cd /workspace/06-finding-bugs && go run ask.go
```

The first two lines should read `23` and `4`. Remove your print and the `fmt` import, and press **Check**. It also tries
`[]int{30, 40}` and an empty van.

The usual slip, tried on this lab's machine: changing `<` to `<=` in the loop as well, to be on the safe side. Then the
loop visits position 3 of a van with three parcels, and `go run ask.go` panics with
`index out of range [3] with length 3`. The first function in the trace is `TotalWeight`, at `van.go:9`. The end of the
loop was right as it was: change one thing at a time.
:::

:::step{type=task task=fix_can_load title="Your turn: a full van takes no more" file="06-finding-bugs/van.go" line="14-19"}
The second function answers a question with yes or no: may this van take one more parcel? The rule: a van may take
another parcel while it holds **fewer** parcels than its limit. When it holds as many as its limit, it is full.

- `CanLoad(9, 10)` gives `true`: there is room for one more.
- `CanLoad(10, 10)` gives `false`: the van is full.
- `CanLoad(0, 0)` gives `false`: a van without any room takes nothing.

`go run ask.go` says `true` for the full van. The function has only two lines, and its variable `room` is the number of
free places. Go through the four moves once more. For the second one you can print `room` before the `return`, or add
questions of your own to `ask.go`, for example `fmt.Println(van.CanLoad(9, 10))`. What is `room` in a van that is exactly
full, and what does the last line make of it?

```bash run
cd /workspace/06-finding-bugs && go run ask.go
```

When the third line reads `false`, remove your debugging line and press **Check**. It also tries `CanLoad(0, 5)`, an
empty van with room for 5 (`true`), and `CanLoad(12, 10)`, an overloaded one (`false`).

There is more than one right way to write the repaired line. Check accepts each of them.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
In a Go panic, which function is listed first?
:::
- [x] The one where the panic happened
- [ ] `main`, because every program starts there
- [ ] The one that stands first in the file
:::explain
The newest call comes first. `main.main` is at the bottom, where everything began.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
A function compiles, runs and returns a wrong number. What helps first?
:::
- [ ] Reading the compile errors once more, from the top
- [x] Printing its values for a tiny input
- [ ] Writing the function again from scratch, more carefully
:::explain
There is no error to read. Make the hidden values visible, with an input so small that you know the right answer.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `index out of range [0] with length 0` tell you?
:::
- [ ] The slice has one item, and it is the number 0
- [ ] The slice is fine, but its first item is empty
- [x] The slice is empty, so it has no first item
:::explain
The number in brackets is the position the code asked for. Length 0 means that nothing is in there, so not even position
0 exists.
:::
:::

:::step{type=deep-dive title="Go deeper: Delve, go vet and recover"}
**Delve.** A **debugger** is a tool that pauses a running program on a line you choose, so you can look at every
variable at that moment. Go's is called Delve (`dlv debug`); it is a separate download, not part of Go, and this lab's
machine does not have it, so in this course you debug with prints. Editors with the Go extension use Delve when you
click next to a line number.

**go vet.** `go vet .` is Go's second reader. It looks for code that compiles but is probably not what you meant. We left
`fmt.Println("i = %d", i)` in `van.go`: it compiles, and it prints the `%d` just as it stands, because only `Printf` puts
a value in its place. `go vet .` answered `fmt.Println call has possible Printf formatting directive %d`, with the file and
the line. LabBox's Check asks it too. When your answer is right and `go vet` still finds something, you pass, and the
remark stands under the result as a friendly note.

**recover.** A function called with `defer` (chapter 13 explains it) can call `recover()` to catch a panic and carry on.
Servers use it so one bad request cannot crash the whole server. Most code should simply avoid panicking.

**Off-by-one.** Starting at 1 instead of 0, or `>=` instead of `>`: programmers call these **off-by-one** bugs, and
they happen in every language, every day. You have now fixed both kinds.

**What a quiet bug costs.** A wrong total in a parcel tracker means vans sent out overloaded or half empty, and nobody
notices until a driver complains. That is why real teams write the small questions in `ask.go` down as automatic
**tests** that run on every change: chapter 17 does exactly that.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Tell a compile error, a panic (a loud crash) and a logic bug (a quiet wrong answer) apart.
- Read a Go panic: what went wrong, then the functions, newest first, each with its file and line.
- Hunt a quiet bug in four moves: what did I expect, what do the values say, what is my theory, one change.
- Make hidden values visible with labelled prints, and `%+v` for structs.
- Ask functions small questions with a tiny `go run` program.

:::photo{src="/lesson-images/go/go-06-notes.webp" alt="Handwritten notes about finding bugs in Go: read the panic from the top, newest call first, label your prints, a tiny ask program instead of a REPL, remove the debug import, off by one" ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 1. Parcel can talk, work things out, decide and loop, and you can fix it when it misbehaves.
Next, Part 2: working with data, starting with slices and errors.
:::
