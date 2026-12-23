:::step{type=story title="What do you build while waiting 45 minutes for your code to compile?"}
In September 2007, Rob Pike, an engineer at Google, started a build of a huge C++ program. A **build** is the step
where a tool turns the code people write into a program the computer can run. On Google's big cluster of build
machines, this one took about 45 minutes. While he waited, Pike talked with his colleague Robert Griesemer, and the
conversation turned into a question: could a language be designed that builds in seconds, reads clearly, and makes it
easy for a program to do many things at once? Before the build was finished, Ken Thompson had joined them, and the three
had decided to do something about it. Two years later they released the answer. Its name is **Go**.

Today Go runs a large part of the internet's machinery: Docker (which packs programs into containers) and Kubernetes
(which runs those containers on many machines) are both written in Go, and so are countless servers. The machine
behind this lab runs your code inside a Docker container, so Go is already working for you right now.

Go also has opinions. There are programs that run without a word of complaint in most other languages, and that Go
refuses to run at all. By the end of this chapter you will have met that strictness, read its exact messages, and seen
why so many teams like it.

Your project for this course is **Parcel**, a small parcel tracker: parcels, weights, vans and deliveries. Today Parcel
says its very first words.

:::mission
Make Parcel introduce itself, then fix a program that Go refuses to run.
:::
:::

:::step{type=history title="The story of Go"}
Go was designed at Google by Robert Griesemer, **Rob Pike** and **Ken Thompson**. Ken Thompson had already created Unix
with Dennis Ritchie, decades earlier:

:::photo{src="/lesson-images/go/ken-thompson-dennis-ritchie.webp" alt="Ken Thompson, with glasses and a long beard, smiling next to Dennis Ritchie, who has a grey beard" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Ken_Thompson_and_Dennis_Ritchie--1973.jpg"}
Ken Thompson (left), co-creator of Unix and later of Go, with Dennis Ritchie, creator of the C language.
:::

And every Go programmer knows this little creature: the **Go Gopher**, drawn by Renee French, Go's mascot since the
start.

:::photo{src="/lesson-images/go/go-gopher.webp" alt="The Go Gopher: a round, light blue cartoon rodent with big round eyes and two front teeth, standing upright" credit="Renee French" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File:Go_gopher_frontpage.png"}
The Go Gopher, by Renee French.
:::

:::timeline
- **2007** In September, Griesemer, Pike and Thompson start sketching Go at Google.
- **2009** On 10 November, Go is announced as **open source**: anyone may read, use and change its code.
- **2012** Go 1.0, with a promise: a program written for Go 1 keeps working, unchanged, with every later Go 1 version.
- **2015** Go 1.5: the **compiler** (the program that turns Go code into a runnable program) is now written in Go
  itself, no longer in C.
- **2022** Go 1.18 adds **generics** (functions that work for many types; chapter 9 meets them), after more than a
  decade of careful design.

Your lab machine runs Go 1.27, from August 2026. Thanks to that 2012 promise, old programs keep their value: code that
somebody wrote for Go 1.0 is still meant to build with it, unchanged. The promise works in that direction only. A few
things you will use in this course are young (the package `slices` came in 2023, for example), and an older Go does not
know them.
:::
:::

:::step{type=try title="Run your first program" file="01-hello-go/first.go" line="4-13"}
Here is `first.go`, a complete Go program:

```go
package main

import "fmt"

func main() {
	fmt.Println("Hello from Parcel!")
	fmt.Println("Today's van carries 3 parcels.")
	fmt.Println(3*4, "kilograms in all")
	fmt.Println("Done.")
}
```

Read it line by line (the line numbers are the ones you will see in the editor):

- Line 4, `package main`. Go code is organised in **packages**: a package is a group of code with a name. The name
  `main` is special: it says "this is a program you can run", not a library for other code.
- Line 6, `import "fmt"`. Go comes with a large set of ready packages, called the **standard library**. `import`
  brings one of them into this file. `fmt` (say "fumpt" or "format") is the package for formatting and printing text.
- Line 8, `func main() {`. `func` starts a **function**, a named block of instructions (chapter 2 is all about them).
  A program that is `package main` starts by running its function called `main`. The curly brackets `{` and `}` on
  lines 8 and 13 mark where the function's body begins and ends.
- Lines 9 to 12, `fmt.Println(...)`. The dot means "the `Println` that lives in package `fmt`". `Println` means
  "print a line": it prints what you give it between the round brackets, then moves to a new line. Text goes inside
  double quotes, `"like this"`; a piece of text in quotes is called a **string**.

Now run it. The commands of this course stand in boxes like the one below, with a button **Run in terminal**. Press
it. Your workplace opens next to this lesson (the first time, your machine needs a few seconds to start): your files,
an editor to write in, and under the editor the **terminal**, the panel where you type commands. The button types the
command for you. Then press **Enter** in the terminal, and the command runs. (On a phone the page only shows the
lesson. For the commands and the tasks, open it on a computer or a tablet.)

```bash run
cd /workspace/01-hello-go && go run first.go
```

```text
Hello from Parcel!
Today's van carries 3 parcels.
12 kilograms in all
Done.
```

You have just run your first Go program. Now look at the line in front of your command. The terminal shows it whenever
it waits for you. It is called the **prompt**:

```text
learner@go-basics:/workspace$
```

Read it from left to right: you are the user `learner`, on a machine called `go-basics`, in the folder `/workspace`.
The `$` means: your turn. After this command the prompt ends in `/workspace/01-hello-go$`, because the first half of
the command moved you there:

- `cd /workspace/01-hello-go` moved the terminal into this chapter's folder (`cd` means "change directory", and a
  directory is a folder). `&&` means "then, if that worked". Every chapter has its own folder in `/workspace`. Its
  commands give the whole path to it, from the first `/` on, so they work wherever you are.
- `go run first.go` **compiled** the file, which means it translated your Go code into **machine code**, the raw
  instructions the computer's processor understands. Then it ran that machine code at once.

Compiling is fast here because Go keeps the work it has already done in a **cache** (a folder of saved results) and
uses it again. We timed the command on a lab machine: about a tenth of a second. With an empty cache it took 18
seconds, because Go then had to compile its own `fmt`, and every package that `fmt` needs, before it came to your
file. Your machine starts with the cache already filled, so you will see the fast case.

Look at line 11 of the file: `3*4` has no quotes, so it is not text, it is maths (`*` means times). Go worked it out
first and printed `12`. When `Println` gets two things separated by a comma, it prints both with one space between
them: `12 kilograms in all`.

The first and the third line of the file begin with `//`. That makes a line a **comment**: a note, not an instruction.
Line 3 is a note for people, and Go skips it. Line 1, `//go:build ignore`, is a note for Go's tools. You can leave it
alone. (The "Go deeper" step at the end of this chapter says what it does.)
:::

:::step{type=example title="Worked example: Parcel counts down"}
One more program before you write your own. This one is only to read; it is not in your folder. It prints a countdown:

```go
package main

import "fmt"

func main() {
	fmt.Println("Leaving the depot in...")
	fmt.Println(3)
	fmt.Println(2)
	fmt.Println(1)
	fmt.Println("Go!")
}
```

It prints:

```text
Leaving the depot in...
3
2
1
Go!
```

1. Each `fmt.Println` prints **one line**, in the order the lines are written. Five of them, five lines.
2. Text goes inside double quotes: `"Go!"`. Numbers do not need them.
3. In many languages every instruction ends with a semicolon, `;`. In Go you do not write it: Go adds it for you at the
   end of the line. This is why the `{` must stay on the same line as `func main()`. We moved it to the next line, and
   Go answered `syntax error: unexpected semicolon or newline before {`, because it had already ended the line after
   `main()`.
4. The lines inside the function start with one **tab**. Go's official tool `gofmt` formats every Go file the same
   way (tabs, spaces, where brackets go), so Go code looks alike everywhere and nobody argues about style.
:::

:::step{type=task task=hello_parcel title="Your turn: Parcel says hello" file="01-hello-go/parcel.go"}
Now it is your turn to write a program. Make `parcel.go` print exactly these two lines:

```text
Hello! I am Parcel.
I will track your deliveries.
```

Open `parcel.go` in the editor. It has its `package main` and an empty `func main()`. Two things are still missing:

- `main` has nothing to do. Give it one instruction for each line of text, in the right order, between its `{` and its
  `}`. The line that starts with `// TODO` only marks the place; you can delete it.
- The file does not bring in the package that prints. That goes above `main`, under `package main`.

`first.go` and the countdown have both of these, so look there whenever you are not sure how something is written. The
editor saves by itself, a moment after you stop typing. Then run your program:

```bash run
cd /workspace/01-hello-go && go run parcel.go
```

When it prints those two lines, press **Check**.

The usual slips, each one tried on this lab's machine:

- Forgetting `import "fmt"`: Go answers `undefined: fmt`. It does not know the name until you import the package.
- A small p, `fmt.println(...)`: Go answers `undefined: fmt.println (but have Println)`. Only names that start with a
  capital letter can be used from outside their package (chapter 14 explains why), so the real name is `Println`.
- Only `println(...)`, without `fmt.`: this one runs, and both lines are on the screen, but Check does not accept it.
  This small `println` is a tool inside Go for quick tries. It writes to the place where programs report errors, not to
  their normal output. Real programs use `fmt.Println`.
- Forgetting the quotes, `fmt.Println(Hello! I am Parcel.)`: Go answers
  `syntax error: unexpected ! in argument list; possibly missing comma or )`. Without quotes, Go reads `Hello` as a
  name and then cannot make sense of the `!`.
- Single quotes, `'Hello! I am Parcel.'`: Go answers `more than one character in rune literal`. In Go, single quotes
  hold exactly one character (chapter 8 explains these); text always goes in double quotes.
- A word or full stop not quite right: the program runs, and Check shows what you printed next to what it wanted.
  Compare them letter by letter.
:::

:::step{type=predict title="Guess first"}
:::question
Suppose you add one more line inside `main`: `count := 12`. It makes a **variable**, a name for a value: from now on
the name `count` stands for 12. No other line uses that name. What happens with `go run`?
:::
- [x] Go refuses, and nothing runs
- [ ] The program runs as before, and Go says nothing
- [ ] The program runs, and Go prints a warning about `count`
:::explain
Go treats a variable that nobody uses as an error, and an import that nobody uses too. The next step shows it on a
real file. Unused things are usually mistakes, or leftovers that make code harder to read, so Go stops you from
keeping them.
:::
:::

:::step{type=try title="Go refuses to run this" file="01-hello-go/fixme.go" line="4-16"}
Open `fixme.go`. Somebody was in a hurry:

```go
package main

import (
	"fmt"
	"strings"
)

func main() {
	count := 12
	fmt.Println("Parcel is starting...")
	fmt.Println("Ready to track your deliveries.")
	fmt.Println("Parcels on the van:", 12)
}
```

Two things here are new. Line 6: round brackets after `import` hold a list of packages, one on each line, so this file
imports two. Line 12: `:=` makes a new variable. Its name stands on the left, its value on the right. Now run it:

```bash run
cd /workspace/01-hello-go && go run fixme.go
```

```text
# command-line-arguments
./fixme.go:8:2: "strings" imported and not used
./fixme.go:12:2: declared and not used: count
```

Nothing ran: not even the first `Println`. Read the output line by line:

- `# command-line-arguments` is the name Go gives a program you run by its file name. It only tells you which
  program the errors below belong to.
- `./fixme.go:8:2` means file `fixme.go`, line 8, column 2 (the second character on the line, right after the tab).
  The message says the package `strings` is imported and never used.
- `./fixme.go:12:2` points at line 12: the variable `count` is **declared** (made) and never used.

Two errors, both reported at once. The program imports the `strings` package (Go's package for working with text)
and never uses it, and it creates `count` and never reads it. Many languages allow that, or only print a warning. Go
does not: every import and every variable must be used. Why so strict? An unused variable is often a mistake (you
meant to print `count` and typed something else), and an unused import makes every build do work for nothing. On
a project with thousands of files, the Go team decided it was cheaper to stop such leftovers at once than to let
them pile up.
:::

:::step{type=concept title="What go run does with your file"}
Why did nothing run at all, not even the good lines? Because `go run` makes a journey with two stages, and `fixme.go`
never got past the first. Press Play:

:::diagram{name="go-runs-a-file"}
Go checks the whole file, compiles it to machine code, then runs it; a check failure means nothing runs at all.
:::

1. **Before anything runs**, Go checks the whole file: its grammar (brackets, quotes, commas in the right places),
   that every name you use exists, that every value has a type that fits where you use it (chapter 3 explains
   **types**), and that every import and every variable is used. Any problem is a **compile error**, and not a single
   line of your program runs.
2. **While it runs**, something can still go wrong, like asking for a parcel that is not there. Go stops with a
   **panic** at that line. The lines before it already ran, and their output is already on the screen. You will see one
   in a moment.

So when you see a compile error, never look at what the program "did". It did nothing yet. Read the message, go to the
line it names, repair it, and run again.
:::

:::step{type=task task=fix_first_errors title="Your turn: make Go happy" file="01-hello-go/fixme.go"}
Repair `fixme.go`, so that it runs and prints these three lines:

```text
Parcel is starting...
Ready to track your deliveries.
Parcels on the van: 12
```

Both complaints are about something that is there and that no line uses. For each of the two there are two ways out:
delete it, or use it. Decide one at a time:

- `strings`: does any line of this program need that package?
- `count`: the last line shows how many parcels are on the van. Somebody typed the number 12 there a second time. In
  real code such a number should stand in one place only, in `count`, and the last line should take it from there.

Run the program again after each repair, and read what Go says next:

```bash run
cd /workspace/01-hello-go && go run fixme.go
```

When it prints the three lines, press **Check**.

The usual slips, each one tried on this lab's machine:

- Fixing only one error: Go then reports the other one alone. That is normal; fix it and run again.
- Deleting `"fmt"` instead of `"strings"`: Go still answers `"strings" imported and not used` and
  `declared and not used: count`, and now also `undefined: fmt`, once for each of the three `Println` lines.
- Writing `count` inside the quotes, `"Parcels on the van: count"`: Go still says `declared and not used: count`.
  Between quotes it is only text, five letters. A variable stands outside the quotes, after a comma.
- Deleting the line `count := 12` instead of using it also makes the program run and print the right lines, and
  Check accepts it. The task asks you to use `count`, because in real code the variable is usually there for a
  reason.
:::

:::step{type=try title="A program that stops halfway" file="01-hello-go/crash.go" line="8-14"}
`fixme.go` was stopped in the first stage. Now a program that gets through the first stage and falls in the second.
Open `crash.go`. No typo at all:

```go
parcels := []string{"Books", "Lamp"}
fmt.Println("Parcels:", len(parcels))
next := 5
fmt.Println("Next up:", parcels[next])
fmt.Println("This line never runs.")
```

First, the new pieces of code, read line by line:

- Line 9, `parcels := []string{"Books", "Lamp"}`. A new variable with the name `parcels`. Its value is not one text but
  a list of them: `[]string{...}` is a list of strings, here with two items. Go calls such a list a **slice**
  (chapter 7 explains the name).
- Line 10, `len(parcels)` gives the length of the list: `2`.
- Line 12, `parcels[next]` asks for the item at a **position**, called an **index**. Positions start at 0, so
  `"Books"` is `parcels[0]` and `"Lamp"` is `parcels[1]`. `next` is 5, so this asks for `parcels[5]`.

Run it:

```bash run
cd /workspace/01-hello-go && go run crash.go
```

```text
Parcels: 2
panic: runtime error: index out of range [5] with length 2

goroutine 1 [running]:
main.main()
	/workspace/01-hello-go/crash.go:12 +0x73
exit status 2
```

`Parcels: 2` printed, so line 10 ran. Then line 12 panicked: the list has 2 parcels, at positions 0 and 1, so there is
no parcel at position 5. The words around it look worse than they are. Read them like a detective:

1. **What** went wrong: `index out of range [5] with length 2`. It even tells you the index you asked for and the
   real length.
2. **Where**: `crash.go:12`, file `crash.go`, line 12. The `+0x73` after it is a position inside the compiled machine
   code; you can ignore it.
3. `goroutine 1 [running]` names the part of the program that was running. A **goroutine** is Go's word for one line
   of work in a running program (chapter 16 runs many at once); a simple program like this has just one.
4. `exit status 2` is a number that the program handed back when it stopped. `0` means "all went well"; anything else
   means it failed, and Go uses `2` after a panic. `go run` had started your program, so `go run` got the number, and
   it shows it to you.

Line 13 never printed. Chapter 6 reads longer panics properly.

The two kinds of trouble side by side:

| | Compile error | Panic |
|---|---|---|
| When Go finds it | before anything runs | while the program runs |
| Does any line of your program run? | no, none | yes, every line before the problem |
| What you see first | `# command-line-arguments`, then `./file.go:line:column: message` | your program's output, then `panic: ...` |
| Example from this chapter | an unused import in `fixme.go` | parcel number 5 of 2 in `crash.go` |
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which function of your program does Go run first?
:::
- [ ] The first function in the file
- [x] `main`
- [ ] The last function in the file
:::explain
A runnable Go program is `package main` with a `func main()`. Your program starts there, wherever `main` stands in the
file. (There is one special name that runs even before it, `init`. You will not need it in this course.)
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `./fixme.go:12:2` point at?
:::
- [x] Line 12 of fixme.go, column 2
- [ ] Line 2 of fixme.go, error number 12
- [ ] The second error on line 12 of fixme.go
:::explain
Go always gives file, line and column, so you can jump straight to the spot.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A program prints two lines, then panics at line 9. What happened?
:::
- [ ] Go found the mistake in line 9 before it ran anything
- [ ] Go left out line 9 and ran all the other lines
- [x] It compiled and ran, until line 9 went wrong
:::explain
Output before the panic means the program compiled and started. A compile error stops everything before the first
line runs, so your program prints nothing at all; you see only Go's error lines. And a panic ends the program: the
lines after line 9 did not run.
:::
:::

:::step{type=deep-dive title="Go deeper: go build, gofmt and the Go Playground"}
**The line `//go:build ignore`.** This folder holds four small programs, and each one has its own `func main`. Normally
all files in a folder belong to one package, and one package may have only one `main`. We removed the line from two of
these files and asked Go to run the folder: it answered `main redeclared in this block`. The line tells Go's tools to
leave the file out of the folder's package. You can still run it by its name, as you did with every program here.

**go build.** `go run` compiles to a temporary program, runs it, and throws it away. `go build first.go` keeps the
program: it leaves a file called `first` in the folder, and `./first` runs it. On this lab machine that file was
about 2.3 MB (2,342,457 bytes), and Linux reported it as `not a dynamic executable`: everything it needs, Go's own
runtime included, is inside that one file. You can copy it to another Linux machine with the same kind of processor
and run it there with no Go installed. Most languages need their runtime or many library files installed on the
server as well. That single, self-contained file is a big reason teams pick Go for servers and command-line tools.

**gofmt.** `gofmt -l .` lists the files in a folder that are not in the official style (for this chapter's starter
files it lists none), and `gofmt -w first.go` rewrites a file in that style. Editors such as VS Code can run it every
time you save.

**The Go Playground.** go.dev/play runs small Go programs in your browser: handy for trying one idea when you are
away from a lab machine.

**What a build costs.** Pike's 45-minute build was one big program on many machines. In C and C++, every file that
uses a library re-reads that library's description files (called header files), so a big program can read the same
text thousands of times in one build. Go was designed so that compiling a package saves a short summary of what it
offers, and a file that imports the package reads only that summary. That is the main reason large Go programs
usually build in seconds to a few minutes instead of tens of minutes: less waiting for every engineer, many times a
day.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Run a Go program with `go run file.go`, starting from `func main()` in `package main`.
- Print with `fmt.Println`, after `import "fmt"`.
- Explain that Go checks the whole file first, and refuses unused variables and imports.
- Read a compile error's file:line:column, and a panic's message and line.
- Tell a compile error (nothing runs) from a panic (it stops partway, at one line).

:::photo{src="/lesson-images/go/go-01-notes.webp" alt="Handwritten notes about a first Go program: package main and func main, import fmt, go run file.go, Go checks everything first, unused import or variable means it will not run, a panic stops at the line" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 2: functions, and a Go trick most languages do not have: one function, two answers.
:::
