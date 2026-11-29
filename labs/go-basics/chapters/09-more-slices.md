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

:::step{type=concept title="A slice is a window onto an array"}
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
The `slices` package (Go 1.21 and later) has the everyday tools:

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
:::

:::step{type=example title="Worked example: the n smallest, without damage"}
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
:::explain
`b := a` copies the window, not the numbers. Both look at the same array.
:::
:::

:::step{type=task task=top_n title="Your turn: the n biggest numbers" file="09-more-slices/slicetools.go" line="4-7"}
Open `slicetools.go` and make `TopN(numbers, n)` return the n biggest numbers, biggest first, **without changing the
slice it was given**.

`TopN([]int{72, 45, 90, 66}, 2)` gives `[90 72]`, `TopN([]int{5, 1}, 5)` gives `[5 1]`, and `n = 0` gives an empty slice.
After the call, the caller's slice is still `[72 45 90 66]`.

Your steps, in words:

1. Import `slices`. Clone `numbers`, and work only on the clone.
2. Sort the clone, then reverse it, so the biggest comes first.
3. If `n` is more than the length, lower it to the length.
4. Return the first `n` items.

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
In `slicetools.go`, make `Unique(items)` return each item once, in the order it first appeared.

`Unique([]string{"Pune", "Goa", "Pune"})` gives `[Pune Goa]`, and `Unique(nil)` gives an empty slice, not `nil`.

Your steps, in words:

1. Make an empty `seen` map and an empty result slice, `[]string{}` (not `nil`).
2. Loop over the items. If an item is not in `seen` yet, mark it seen and append it to the result.
3. Return the result.

```bash run
cd /workspace/09-more-slices && go run run.go
```

The second line should read `[Pune Goa]`. Then press **Check**.

The usual slip: starting the result with `var result []string`. Every list with items works, but `Unique(nil)` then
returns `nil`, and Check says so, because of the JSON difference above.

**Why a map, and not `slices.Contains` on the result?** Both give the right answer. But `Contains` looks through the
whole result for every item, and a map finds a key in about the same time however big it is. We timed both on 20,000
different parcel ids on this lab's machine: the map version took about 3 milliseconds, the `Contains` version about
215 milliseconds, roughly 70 times slower. With twice the items (40,000), the `Contains` version took 1.05 seconds,
more than four times as long, because it does twice as many searches through a result twice as big. This is the "how many laps?" question from chapter 5.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
When does `append` change the array a slice shares with another slice?
:::
- [ ] Never
- [x] When there is room (capacity) behind the slice
- [ ] Always
:::explain
With room left, `append` writes into the shared array. Without room, it moves everything to a new array.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which line makes a truly separate copy of `van`?
:::
- [ ] `c := van`
- [ ] `c := van[:]`
- [x] `c := slices.Clone(van)`
:::explain
The first two only make new windows onto the same array.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What happens with `s[:5]` when `s` has 2 items and capacity 2?
:::
- [ ] It gives the 2 items
- [x] It panics: slice bounds out of range
:::explain
A slice can only grow up to its capacity. Check the length first.
:::
:::

:::step{type=deep-dive title="Go deeper: full slice expressions, and slices of structs"}
**Full slice expressions.** `van[:2:2]` limits the capacity to 2 (the third number is where the capacity ends), so
a later `append` must make a new array and can never overwrite `van`. We tried it: `append(van[:2:2], 50)` gave
`[4 12 50]` and `van` stayed `[4 12 7 9]`. Libraries use it to hand out safe windows.

**Sorting by a rule.** `slices.SortFunc(parcels, func(a, b Parcel) int { return a.Weight - b.Weight })` sorts structs
by any field (chapter 10 has structs). The function returns a negative number when `a` should come first, a positive
one when `b` should, and 0 for a tie.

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

:::photo{src="/lesson-images/go/go-09-notes.webp" alt="Handwritten notes about Go slices: a slice is a window onto an array, length and capacity, two slices can share numbers, append may overwrite, slices.Clone to copy, sort a copy" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 10: maps and structs, and why a map never gives you its keys in the same order twice.
:::
