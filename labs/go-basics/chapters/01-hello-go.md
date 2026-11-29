:::step{type=story title="What do you build while waiting 45 minutes for your code to compile?"}
In September 2007, Rob Pike, an engineer at Google, started a build of a huge C++ program. A **build** is the step
where a tool turns the code people write into a program the computer can run. On Google's big cluster of build
machines, this one took about 45 minutes. While he waited, Pike talked with his colleague Robert Griesemer, and the
conversation turned into a question: could a language be designed that builds in seconds, reads clearly, and makes it
easy for a program to do many things at once? Ken Thompson joined them within days. Two years later they released the
answer. Its name is **Go**.

Today Go runs a large part of the internet's machinery: Docker (which packs programs into containers) and Kubernetes
(which runs those containers on many machines) are both written in Go, and so are countless servers. The machine
behind this lab runs your code inside a Docker container, so Go is already working for you right now.

Go also has opinions. It refuses to run a program that has one unused variable in it. By the end of this chapter you
will have met that strictness, read its exact messages, and seen why so many teams like it.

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
- **2012** Go 1.0, with a promise that a program written for Go 1 keeps working with every later Go 1 version.
- **2015** Go 1.5: the **compiler** (the program that turns Go code into a runnable program) is now written in Go
  itself, no longer in C.
- **2022** Go 1.18 adds **generics** (functions that work for many types; chapter 9 meets them), after more than a
  decade of careful design.

Your lab machine runs Go 1.27. Thanks to that 2012 promise, everything in this course also works on older Go 1
versions from the last few years.
:::
:::

:::step{type=try title="Run your first program" file="01-hello-go/first.go" line="4-13"}
Open `first.go`:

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

Read it line by line (the line numbers are the ones in your editor):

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

Now run it. The **terminal** is the panel below where you type commands. Type this and press Enter:

```bash run
cd /workspace/01-hello-go && go run first.go
```

```text
Hello from Parcel!
Today's van carries 3 parcels.
12 kilograms in all
Done.
```

Here is what that command did:

- `cd /workspace/01-hello-go` moved the terminal into this chapter's folder (`cd` means "change directory", and a
  directory is a folder). `&&` means "then, if that worked".
- `go run first.go` **compiled** the file, which means it translated your Go code into **machine code**, the raw
  instructions the computer's processor understands. Then it ran that machine code at once. Go keeps the work it has
  already done in a **cache** (a folder of saved results) and reuses it. We timed it on this lab's machine: about two
  seconds with an empty cache, and about three hundredths of a second (0.03 s) after that. Your machine starts with
  the cache already filled, so you will mostly see the fast case.

Look at line 11 of the file: `3*4` has no quotes, so it is not text, it is maths (`*` means times). Go worked it out
first and printed `12`. When `Println` gets two things separated by a comma, it prints both with one space between
them: `12 kilograms in all`.

Two lines at the top of the file are not code at all. A line starting with `//` is a **comment**, a note for people
that Go skips (line 3). Line 1, `//go:build ignore`, is a special comment for Go's tools. This folder holds four
small programs, and each one has its own `func main`. Normally every file in a folder belongs to one package, and one
package may only have one `main`: we removed the line from a copy of this folder and Go's checker said
`main redeclared in this block`. The line tells Go's tools to treat each file as a separate little program that you
run by its name. You can leave it alone.
:::

:::step{type=concept title="What go run does with your file"}
Typing `go run first.go` starts a two-stage journey. Press Play:

:::diagram{name="go-runs-a-file"}
Go checks the whole file, compiles it to machine code, then runs it; a check failure means nothing runs at all.
:::

1. **Before anything runs**, Go checks the whole file: its grammar (brackets, quotes, commas in the right places),
   that every name you use exists, that every value has a type that fits where you use it (chapter 3 explains
   **types**), and that nothing was imported or created and then never used. Any problem is a **compile error**,
   and not a single line of your program runs.
2. **While it runs**, something can still go wrong, like asking for a parcel that is not there. Go stops with a
   **panic** at that line. The lines before it already ran, and their output is already on the screen.

The two kinds side by side:

| | Compile error | Panic |
|---|---|---|
| When Go finds it | before anything runs | while the program runs |
| Does any line of your program run? | no, none | yes, every line before the problem |
| What you see first | `# command-line-arguments`, then `./file.go:line:column: message` | your program's output, then `panic: ...` |
| Example from this chapter | an unused import in `fixme.go` | parcel number 5 of 2 in `crash.go` |
:::

:::step{type=try title="A program that stops halfway" file="01-hello-go/crash.go" line="8-14"}
Open `crash.go`. No typo at all:

```go
parcels := []string{"Books", "Lamp"}
fmt.Println("Parcels:", len(parcels))
next := 5
fmt.Println("Next up:", parcels[next])
fmt.Println("This line never runs.")
```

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

First, the new pieces of code, read line by line:

- Line 9, `parcels := []string{"Books", "Lamp"}`. `:=` creates a new **variable**, a name that holds a value; here
  the name is `parcels`. `[]string{...}` is a list of strings with two items. Go calls such a list a **slice**
  (chapter 7 explains the name).
- Line 10, `len(parcels)` gives the length of the list: `2`.
- Line 12, `parcels[next]` asks for the item at a **position**, called an **index**. Positions start at 0, so
  `"Books"` is `parcels[0]` and `"Lamp"` is `parcels[1]`. `next` is 5, so this asks for `parcels[5]`.

Now the output. `Parcels: 2` printed, so line 10 ran. Then line 12 panicked: the list has 2 parcels, at positions 0
and 1, so there is no parcel at position 5. Read the panic like a detective:

1. **What** went wrong: `index out of range [5] with length 2`. It even tells you the index you asked for and the
   real length.
2. **Where**: `crash.go:12`, file `crash.go`, line 12. The `+0x73` after it is a position inside the compiled machine
   code; you can ignore it.
3. `goroutine 1 [running]` names the part of the program that was running. A **goroutine** is Go's word for one line
   of work in a running program (chapter 16 runs many at once); a simple program like this has just one.
4. `exit status 2` is the number the program handed back to the terminal when it stopped. `0` means "all went
   well"; anything else means it failed, and Go uses `2` after a panic.

Line 13 never printed. Chapter 6 reads longer panics properly.
:::

:::step{type=example title="Worked example: Parcel counts down"}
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

```text
Leaving the depot in...
3
2
1
Go!
```

1. Each `fmt.Println` prints **one line**, in the order the lines are written.
2. Text goes inside double quotes: `"Go!"`. Numbers do not need them.
3. No semicolons: Go adds them for you at the end of each line. This is why the `{` must stay on the same line as
   `func main()`: we moved it to the next line and Go answered
   `syntax error: unexpected semicolon or newline before {`, because it had already ended the line after `main()`.
4. The lines inside the function start with one **tab**. Go's official tool `gofmt` formats every Go file the same
   way (tabs, spaces, where brackets go), so Go code looks alike everywhere and nobody argues about style.
:::

:::step{type=task task=hello_parcel title="Your turn: Parcel says hello" file="01-hello-go/parcel.go"}
Open `parcel.go` and make it print exactly these two lines:

```text
Hello! I am Parcel.
I will track your deliveries.
```

The file already has `package main` and an empty `func main()`. Your steps, in words:

1. Under `package main`, add `import "fmt"`, just like line 6 of `first.go`.
2. Replace the `// TODO` line inside `main` with two `fmt.Println` lines, one for each line of text, in that order.
3. Run it:

```bash run
cd /workspace/01-hello-go && go run parcel.go
```

When it prints those two lines, press **Check**.

The usual slips, each one tried on this lab's machine:

- Forgetting `import "fmt"`: Go answers `undefined: fmt`. It does not know the name until you import the package.
- A small p, `fmt.println(...)`: Go answers `undefined: fmt.println (but have Println)`. Only names that start with a
  capital letter can be used from outside their package (chapter 14 explains why), so the real name is `Println`.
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
A Go file declares a variable `count := 12` and never uses it. What happens with `go run`?
:::
- [ ] It runs, and ignores `count`
- [ ] It runs, with a warning
- [x] It refuses to run: a compile error
:::explain
Go treats unused variables and unused imports as errors. Unused things are usually mistakes, or leftovers that make
code harder to read, so Go stops you from keeping them.
:::
:::

:::step{type=try title="Go refuses to run this" file="01-hello-go/fixme.go" line="4-16"}
Open `fixme.go` and try to run it:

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
- `./fixme.go:12:2` points at line 12: the variable `count` is created and never used.

Two errors, both reported at once. The program imports the `strings` package (Go's package for working with text)
and never uses it, and it creates `count` and never reads it. Many languages allow that, or only print a warning. Go
does not: every import and every variable must be used. Why so strict? An unused variable is often a mistake (you
meant to print `count` and typed something else), and an unused import makes every build do work for nothing. On
a project with thousands of files, the Go team decided it was cheaper to stop such leftovers at once than to let
them pile up.
:::

:::step{type=task task=fix_first_errors title="Your turn: make Go happy" file="01-hello-go/fixme.go"}
Fix `fixme.go` so it runs. Your steps, in words:

1. In the `import ( ... )` block, delete the line `"strings"`. Keep `"fmt"`: the program uses it. (Round brackets
   after `import` let one `import` bring in several packages, one per line.)
2. On the last `fmt.Println` line, put `count` where the number `12` is, so the variable is used.
3. Run `go run fixme.go` again after each fix, and read what Go says next.

When it works it prints:

```text
Parcel is starting...
Ready to track your deliveries.
Parcels on the van: 12
```

Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Fixing only one error: Go then reports the other one alone. That is normal; fix it and run again.
- Deleting `"fmt"` instead of `"strings"`: Go answers `undefined: fmt`, once for each of the three `Println` lines,
  and still `declared and not used: count`.
- Deleting the line `count := 12` instead of using it also makes the program run and print the right lines, and
  Check accepts it. The task asks you to use `count`, because in real code the variable is usually there for a
  reason.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which function does Go run first when a program starts?
:::
- [ ] The first function in the file
- [x] `main`, in `package main`
- [ ] `init`, always
:::explain
A runnable Go program is `package main` with a `func main()`. That is where it starts.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `./fixme.go:12:2` point at?
:::
- [x] File fixme.go, line 12, column 2
- [ ] Error number 12, version 2
- [ ] Line 2 of fixme.go
:::explain
Go always gives file, line and column, so you can jump straight to the spot.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A program prints two lines, then panics at line 9. What happened?
:::
- [x] It compiled fine, ran, and line 9 went wrong while running
- [ ] Go found the mistake before running anything
:::explain
Output before the panic means the program compiled and started. A compile error stops everything before the first
line runs, so your program prints nothing at all; you see only Go's error lines.
:::
:::

:::step{type=deep-dive title="Go deeper: go build, gofmt and the Go Playground"}
**go build.** `go run` compiles to a temporary program, runs it, and throws it away. `go build first.go` keeps the
program: it leaves a file called `first` in the folder, and `./first` runs it. On this lab machine that file was
about 2.3 MB (2,342,433 bytes), and Linux reported it as `not a dynamic executable`: everything it needs, Go's own
runtime included, is inside that one file. You can copy it to another Linux machine with the same kind of processor
and run it there with no Go installed. Most languages need their runtime or many library files installed on the
server as well. That single, self-contained file is a big reason teams pick Go for servers and command-line tools.

**gofmt.** `gofmt -l .` lists the files in a folder that are not in the official style (for this chapter's starter
files it lists none), and `gofmt -w first.go` rewrites a file in that style. The VS Code editor in this lab can run
it every time you save.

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
