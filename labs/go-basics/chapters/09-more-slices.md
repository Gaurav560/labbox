:::step{type=story title="Can changing one slice change another?"}
Take Parcel's van: four parcels. Make a second slice of just the first two, and change its first parcel. Which slices
changed? Only the second one, surely: it is a different variable.

Run it, and the **van** changed too. Then append a parcel to the small slice, and the van changes again, in a place
you never touched. This is the most surprising thing about Go slices, and the one most likely to cause a real bug. By
the end of this chapter you will know exactly why it happens, and the one function that makes it safe.

:::mission
Write `TopN`, which picks the n biggest numbers without disturbing the caller's slice, and `Unique`, which keeps each
item once.
:::
:::

:::step{type=try title="Two slices, one secret" file="09-more-slices/shared.go" line="9-20"}
Open `shared.go`:

```go
van := []int{4, 12, 7, 9}
front := van[:2]
front[0] = 99
fmt.Println(van, front)

front = append(front, 50)
fmt.Println(van, front)
```

```bash run
cd /workspace/09-more-slices && go run shared.go
```

```text
[99 12 7 9] [99 12]
[99 12 50 9] [99 12 50]
99 1 3 4
```

First, the new code: `van[:2]` leaves out the start, which means "from position 0", so it is positions 0 and 1.

- Output line 1 (from line 12): changing `front[0]` changed `van[0]` as well. Both show `99`.
- Output line 2 (from line 15): appending 50 to `front` **overwrote** the 7 in `van`, at position 2.
- Output line 3 (from line 20) is about a real copy and about **capacity**, both explained in the next step:
  `99 1` says the copy called `safe` changed without touching `van`, and `3 4` is the length and capacity of `front`.
:::

:::step{type=concept title="A slice is a window onto an array" file="09-more-slices/shared.go" line="9-20"}
A slice does not hold its numbers. The numbers live in an **array** (chapter 7's deep dive: a fixed row of values
in memory), and the slice is a small **window** onto that array, with three parts:

| Part | What it says | For `van` | For `front := van[:2]` |
|---|---|---|---|
| start | where in the array the window begins | position 0 | position 0 (the same array) |
| length, `len` | how many items you can see | 4 | 2 |
| capacity, `cap` | how many slots there are from the start to the end of the array | 4 | 4 |

`front := van[:2]` made a new window onto the **same** array: length 2, capacity 4. So `front[0] = 99` wrote into the
shared array, and `van` saw it.

Then `append(front, 50)`: the window had room behind it (length 2, capacity 4), so `append` simply wrote 50 into the
next slot of the shared array, which was `van[2]`, and gave back a window of length 3. That is the `3 4` on the last
output line. Only when there is no room left does `append` make a fresh, bigger array and copy the items into it;
after that, the two slices no longer share anything.

To get a truly separate slice, copy it. Lines 17 and 18 do it by hand: `make([]int, len(van))` makes a new slice of
four zeros with its own array, and `copy(safe, van)` copies the numbers into it. `slices.Clone(van)` does both in one
call. That is the last line of the output: changing `safe` to 1 left `van[0]` at 99.

:::picture{name="envelope-address"}
Two envelopes with the same address lead to the same house.
:::
:::

:::step{type=try title="Sort a copy, not the original" file="09-more-slices/sorting.go" line="12-17"}
The `slices` package (Go 1.21 and later) has the everyday tools. `sorting.go` tries five of them:

```go
weights := []int{12, 4, 9}
sorted := slices.Clone(weights)
slices.Sort(sorted)
fmt.Println(weights, sorted)
slices.Reverse(sorted)
fmt.Println(sorted, slices.Contains(weights, 9), slices.Index(weights, 9))
```

```bash run
cd /workspace/09-more-slices && go run sorting.go
```

```text
[12 4 9] [4 9 12]
[12 9 4] true 2
```

Line by line (`sorting.go`, lines 12 to 17):

- `slices.Clone(weights)` made a copy with its own array.
- `slices.Sort(sorted)` sorted the copy **in place**: it rearranged the numbers inside `sorted` itself and gave
  nothing back. The original `weights` kept its order: `[12 4 9] [4 9 12]`.
- `slices.Reverse(sorted)` turned it round, in place too: `[12 9 4]`.
- `slices.Contains(weights, 9)` asked "is 9 in there?": `true`. `slices.Index(weights, 9)` asked "at which
  position?": `2`. (When the value is missing, `Index` gives `-1`.)

What if you sort without cloning? We tried it on the marks `[72 45 90 66]`: the function returned the right top two,
`[90 72]`, and the caller's slice afterwards read `[90 72 66 45]`. The function had quietly reordered numbers that
belonged to someone else.

One more thing is worth a look. `sorted` holds ints. Does `slices.Sort` work for strings too? We gave it the slice
`[Pune Goa Agra]`, and it came back as `[Agra Goa Pune]`. One function for many types is called a **generic** function.
Go has them since version 1.18, from 2022 (chapter 1's timeline). Before that, its library needed one function for each
type: `sort.Ints` for ints, `sort.Strings` for strings. Later in this chapter you write one yourself.
:::

:::step{type=example title="Worked example: the n smallest, without damage"}
A function that picks the n smallest numbers and leaves its input as it was (only to read, it is not in your folder):

```go
func BottomN(numbers []int, n int) []int {
	sorted := slices.Clone(numbers)
	slices.Sort(sorted)
	if n > len(sorted) {
		n = len(sorted)
	}
	return sorted[:n]
}
```

1. Clone first: `slices.Sort` sorts in place, and `numbers` belongs to the caller.
2. Sort the copy, smallest first.
3. Never ask for more than there is: `sorted[:5]` on 2 items would panic (chapter 7 showed the message). The `if`
   lowers `n` to the length first. Go also has built-in `min` and `max` (since Go 1.21): `min(n, len(sorted))`
   gives the smaller of the two.
4. `sorted[:n]` is the first n items of the sorted copy. With `n = 0` it is an empty slice, with no `if` needed.
:::

:::step{type=predict title="Guess first"}
:::question
`a := []int{1, 2, 3}; b := a; b[0] = 9`. What is `a[0]`?
:::
- [x] `9`
- [ ] `1`
- [ ] `0`
:::explain
`b := a` copies the window, not the numbers. Both look at the same array.
:::
:::

:::step{type=task task=top_n title="Your turn: the n biggest numbers" file="09-more-slices/slicetools.go" line="4-7"}
Open `slicetools.go`. `TopN(numbers, n)` picks the n biggest numbers, biggest first, and keeps its hands off the slice
it was given:

- `TopN([]int{72, 45, 90, 66}, 2)` gives `[90 72]`, and the caller's slice is still `[72 45 90 66]` after the call.
- `TopN([]int{5, 1}, 5)` gives `[5 1]`: five were asked for, but there are only two.
- `TopN([]int{3, 1, 2}, 0)` gives an empty slice.

The worked example picks the smallest ones. Two of its three steps you can keep as they are: work on a copy, and never
ask for more than there is. What about the order? One more function in `sorting.go` helps you there.

```bash run
cd /workspace/09-more-slices && go run run.go
```

The first line should read `[90 72] [72 45 90 66]`: the top two, then the caller's marks, unchanged. Then press
**Check**; it also tries an empty slice and a tie (`[4 4 1]`, top 2 is `[4 4]`).

The usual slip, tried on this lab's machine: sorting `numbers` itself. The answer is right, but the marks come back
as `[90 72 66 45]`, and Check reports that your function changed the caller's slice.
:::

:::step{type=concept title="Sets with a map"}
Go has no set type; a `map[string]bool` does the job (chapter 10 is all about maps):

```go
seen := map[string]bool{}
seen["Pune"] = true
if seen["Goa"] {        // a missing key reads as false
	fmt.Println("been to Goa")
}
```

- `map[string]bool{}` makes an empty **map**: a table that links each **key** (here a string, like `"Pune"`) to a
  **value** (here a `bool`).
- `seen["Pune"] = true` stores `true` under the key `"Pune"`.
- `seen["Goa"]` reads the value for `"Goa"`. That key was never stored, and a missing key gives the value type's zero
  value, `false`. So "have I seen it?" is simply `seen[x]`.

One more detail matters for the next task. `[]string{}` is an empty slice; a plain `var s []string` is `nil`, which
also has length 0. They print the same, `[]`, but they are not the same thing: `nil` means "no slice at all". Some
code treats them differently; for example, turning a slice into JSON (chapter 14) gives `[]` for an empty slice and
`null` for a nil one. So a function that returns a list should return an empty slice when there is nothing in it.

:::picture{name="guest-list"}
A set keeps each item once, like a guest list.
:::
:::

:::step{type=task task=unique title="Your turn: each item once" file="09-more-slices/slicetools.go" line="9-12"}
`Unique(items)`, in the same file, keeps every item once, in the order in which each one first came:

- `Unique([]string{"Pune", "Goa", "Pune"})` gives `[Pune Goa]`.
- `Unique(nil)` gives an empty slice, not `nil`.

You need two things that grow while the loop goes over the items: a set that remembers what was there already, and the
result. For every item, ask the set one question. What has to happen, in the set and in the result, when the item is
new? And what when it is not? Then think about the beginning: what must the result be before the loop, so that it is
right even when the loop never runs?

```bash run
cd /workspace/09-more-slices && go run run.go
```

The second line should read `[Pune Goa]`. `run.go` does not try the empty case. Add it to its `main`, and print the
question itself, because an empty slice and a nil one look the same on the screen:

```go
fmt.Println(slicetools.Unique(nil) == nil)
```

It should say `false`. Then press **Check**.

The usual slip: starting the result with `var result []string`. Every list with items works, but `Unique(nil)` then
returns `nil`, and Check says so, because of the JSON difference above.

**Why a map, and not `slices.Contains` on the result?** Both give the right answer. But `Contains` looks through the
whole result for every item, and a map finds a key in about the same time however big it is. We timed both on 20,000
different parcel ids on this lab's machine: the map version took about 3 milliseconds, the `Contains` version about 0.8
seconds, more than 200 times as long. With twice the items (40,000), the map version was still done in about 10
milliseconds or less, and the `Contains` version took 3.5 seconds, about four times as long as before, because it does
twice as many searches through a result twice as big. This is the "how many laps?" question from chapter 5.
:::

:::step{type=try title="One function for every type" file="09-more-slices/generic.go" line="11-37"}
Your `Unique` works for strings. Tomorrow somebody needs the same for a list of weights. We gave ours the ints `7, 3, 7`,
and Go refused: `cannot use []int{…} (value of type []int) as []string value in argument to slicetools.Unique`. Would you
write a second function now, `UniqueInts`, with the same lines? And a third one for floats? `slices.Sort` takes ints and
strings alike. Open `generic.go` to see how such a **generic** function is made:

```go
func CountOf[T comparable](items []T, wanted T) int {
	count := 0
	for _, it := range items {
		if it == wanted {
			count++
		}
	}
	return count
}
```

```bash run
cd /workspace/09-more-slices && go run generic.go
```

```text
2
3
12 2.5 Pune
```

One and the same `CountOf` gave the first two lines. First it counted how often `"Pune"` stands in a list of cities, then
how often `4` stands in a list of weights. All that is new stands in line 12:

- **`T`** in the square brackets is a **type parameter**: a place for a type that nobody knows yet. After it, the line
  reads like any other: `items` is a list of `T`, and `wanted` is one `T`.
- Every call fills that place. In line 34 Go sees a list of strings, so for this call `T` is `string`. You do not have to
  write it down. Go works it out from what you pass, which is called **type inference**.
- From there on, Go is as strict as ever. We asked for the text `"4"` in a list of ints, and got
  `cannot use "4" (untyped string constant) as int value in argument to CountOf`.
- **`comparable`** is a **constraint**. It says what a type must be able to do before it may take the place of `T`. Here
  that is `==`, because line 15 needs it.

These three constraints are enough for a long time:

| Constraint | Which types fit | What your function may do with a `T` |
|---|---|---|
| `any` | every type | keep it, give it back, print it |
| `comparable` | numbers, strings, bools, and all others that know `==` | also `==` and `!=`, and use it as the key of a map |
| `cmp.Ordered` | numbers and strings | also `<` and `>` |

`Biggest` in line 23 asks for more than `CountOf` does: it needs `>`, so its constraint is `cmp.Ordered`, from the package
`cmp` (for "compare"). If a constraint promises too little, Go stops you. With `[T any]` in line 12 we got
`invalid operation: it == wanted (incomparable types in type set)`.

Now make your own `Unique` generic. The loop stays exactly as it is; only types change. In our `Unique`, the word `string`
stands in four places. Which of them mean "the type of an item"? And which constraint does the key of a map need? Then give
`run.go` one more line and run it:

```go
fmt.Println(slicetools.Unique([]int{7, 3, 7}))
```

It should print `[7 3]`, and the line above it still `[Pune Goa]`. (**Check** accepts both kinds of `Unique`.) If your line
with `Unique(nil)` is still there, Go now says `cannot infer T`. A bare `nil` does not tell which kind of list is meant.
Take the line out, or write `Unique([]string(nil))`.

When should you write a generic function? Not at once. Write the plain one first, for the type that you have. When you are
about to copy it for a second type, turn it into a generic one, as you did just now.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
When does `append` change the array a slice shares with another slice?
:::
- [ ] Never: `append` always makes a new array
- [x] When there is room behind the slice
- [ ] Always: `append` never makes a new array
:::explain
The room behind a slice is its capacity minus its length. With room left, `append` writes into the shared array. Without
room, it makes a new array and moves everything there.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which line makes a truly separate copy of `weights`?
:::
- [x] `c := slices.Clone(weights)`
- [ ] `c := weights[0:len(weights)]`
- [ ] `c := weights`
:::explain
The other two lines only make new windows onto the same array. Change `c[0]` there, and `weights[0]` changes too.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What happens with `s[:5]` when `s` has 2 items and capacity 2?
:::
- [ ] It gives the 2 items that are there
- [ ] It gives the 2 items and three zeros
- [x] It panics
:::explain
The message is `slice bounds out of range [:5] with capacity 2`. A window can only reach to the end of its array. Check
the length first.
:::
:::

:::step{type=deep-dive title="Go deeper: full slice expressions, and how a slice grows"}
**Full slice expressions.** `van[:2:2]` limits the capacity to 2 (the third number is where the capacity ends), so
a later `append` must make a new array and can never overwrite `van`. We tried it: `append(van[:2:2], 50)` gave
`[4 12 50]` and `van` stayed `[4 12 7 9]`. Libraries use it to hand out safe windows.

**Growth.** When `append` needs room, it makes a bigger array and copies everything across. Copying is work, so it
grows ahead: we appended 2,000 numbers one at a time and printed the capacity each time it changed:
`4 8 16 32 64 128 256 512 848 1280 1792 2560`. It doubled up to 512, then grew by smaller steps. So 2,000 appends
needed only 12 new arrays, and appending one at a time stays fast. When you know the size in advance,
`make([]int, 0, 2000)` makes the room once.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain a slice as a window onto an array, with a length and a capacity.
- Predict when two slices share their numbers, and when `append` overwrites a neighbour.
- Copy with `slices.Clone` before changing something the caller owns.
- Use `slices.Sort`, `Reverse`, `Contains` and `Index`, and a `map[string]bool` as a set.
- Turn a function for one type into a generic one, with a type parameter and the constraint that it needs.

:::photo{src="/lesson-images/go/go-09-notes.webp" alt="Handwritten notes about Go slices: a slice is a window onto an array, length and capacity, two slices can share numbers, append may overwrite, slices.Clone to copy, sort a copy" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 10: maps and structs, and why a map never gives you its keys in the same order twice.
:::
