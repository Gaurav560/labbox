:::step{type=story title="Why does a map change its order every time?"}
A **map** is Go's lookup table: you store a value under a **key** (chapter 9 used one as a set) and find it again
by that key. Put five cities into a Go map, then walk through it three times, printing the keys. You would expect the
same order three times. We ran it twice on this lab's machine:

```text
round 1: Goa Kochi Agra Pune Delhi
round 2: Delhi Goa Kochi Agra Pune
round 3: Kochi Agra Pune Delhi Goa
```

```text
round 1: Pune Delhi Goa Kochi Agra
round 2: Kochi Agra Pune Delhi Goa
round 3: Delhi Goa Kochi Agra Pune
```

The order changes from round to round and from run to run. (Some rounds are the same, by luck. How often, you will see
below.) That is not a bug: Go's designers **made it random on purpose**. By the end of this chapter you will know why, and
how the counter at Parcel's depot finds its best seller fairly, every single time.

Some machines are built to be unpredictable on purpose. A lottery machine mixes the balls so nobody can guess the
order they come out. Go's maps do the same with their keys.

:::photo{src="/lesson-images/go/lottery.webp" alt="A lottery ball machine: a clear drum with a mixing paddle, below a rack of coloured numbered balls" credit="Graphoscanada" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File:TheBiLLeLottoBallMachine2012.jpg"}
A lottery ball machine: the order is random by design.
:::

Maps come with their partner: the **struct**, Go's way of bundling the fields of one thing, like a parcel's ID, weight
and city.

:::mission
Write `CountByItem`, which adds up the quantity of each item sold, and `Busiest`, which finds the best seller with a
fair tie rule.
:::
:::

:::step{type=concept title="A map: look things up by key"}
A **map** stores values by key:

```go
waiting := map[string]int{"Pune": 3, "Delhi": 7}
waiting["Pune"]++          // 4
waiting["Goa"]             // 0: a missing key gives the zero value
n, ok := waiting["Goa"]    // 0 false: ok says whether it was really there
delete(waiting, "Delhi")
```

Line by line:

- `map[string]int{"Pune": 3, "Delhi": 7}` makes a map with two entries. `map[string]int` reads "a map from strings to
  ints": every key is a string, every value an int.
- `waiting["Pune"]++` adds one to the value stored under `"Pune"`.
- `waiting["Goa"]` reads a key that is not there. It never panics: it gives the zero value, `0`. So counting with
  `counts[key]++` just works, even the first time a key appears.
- `n, ok := waiting["Goa"]` is the **comma ok** form: the second result, `ok`, is `true` only when the key really
  exists. Use it when a real `0` and "missing" must be told apart.
- `delete(waiting, "Delhi")` removes a key. Deleting a key that is not there does nothing.

How does a map find a key so fast (chapter 9 measured it)? It turns each key into a number with a **hash function**,
a fixed recipe that mixes the key's bytes, and uses that number to pick where in memory to store the entry. Looking
the key up later repeats the recipe and goes straight to that place, instead of searching. This is why maps are also
called **hash tables**, and why a map cannot promise to give your entries back in the order in which you added them.

:::picture{name="phone-book"}
Look a value up by its name, like a number in a phone book.
:::
:::

:::step{type=try title="A parcel as a struct, and a map of depots" file="10-maps-and-structs/depots.go" line="8-27"}
Open `depots.go`:

```go
type Parcel struct {
	ID     string
	Weight int
	City   string
}
```

A **struct** groups named **fields** into one type. `type Parcel struct { ... }` makes a new type called `Parcel`;
every `Parcel` value has an `ID` (a string), a `Weight` (an int) and a `City` (a string). The capital letters make
the fields usable from other packages (chapter 2's rule). Below it, `main` makes one parcel and one map:

```go
p := Parcel{ID: "P-101", Weight: 4, City: "Pune"}
fmt.Println(p)
fmt.Printf("%+v\n", p)
p.Weight = 5
fmt.Println(p.Weight)

waiting := map[string]int{"Pune": 3, "Delhi": 7}
waiting["Pune"]++
fmt.Println(waiting["Pune"], waiting["Goa"])
n, ok := waiting["Goa"]
fmt.Println(n, ok)
fmt.Println(len(waiting))
```

Run the file:

```bash run
cd /workspace/10-maps-and-structs && go run depots.go
```

```text
{P-101 4 Pune}
{ID:P-101 Weight:4 City:Pune}
5
4 0
0 false
2
```

Line by line:

- Line 15, `Parcel{ID: "P-101", Weight: 4, City: "Pune"}`, makes one parcel, naming each field. This is called a
  **struct literal**. A field that you leave out gets its zero value.
- Line 16: `fmt.Println` shows only a struct's values, in curly brackets: `{P-101 4 Pune}`.
- Line 17: `%+v` (chapter 6) adds the field names: `{ID:P-101 Weight:4 City:Pune}`.
- Lines 18 and 19: `p.Weight` reads one field with a dot, and `p.Weight = 5` changes it: `5`.
- Lines 21 to 26, the map: Pune went from 3 to 4, Goa is missing so it reads as `0`, the `ok` form says `0 false`
  (really missing), and `len(waiting)` is `2`: reading `"Goa"` did not add it.
:::

:::step{type=try title="The random order" file="10-maps-and-structs/order.go" line="9-16"}
Now the puzzle. `order.go` walks the same map three times, with a loop inside a loop (chapter 5):

```go
for round := 1; round <= 3; round++ {
	fmt.Print("round ", round, ":")
	for city := range waiting {
		fmt.Print(" ", city)
	}
	fmt.Println()
}
```

`for city := range waiting` gives the map's keys, one per lap. `fmt.Print` prints like `Println`, but it does not end the
line, so the five cities land next to each other. Run the file a few times:

```bash run
cd /workspace/10-maps-and-structs && go run order.go
```

Your orders will most likely differ from the ones above, and from those of your own last run. Go deliberately starts
each walk through a map at a random place. In a map as small as this one you can see it: after Agra always comes Pune,
only the start moves. (With twelve cities, our first round began `Goa Bhopal Patna Delhi Kochi`: nothing like the order we
had written them in.)

You will also see equal rounds, and that is no mistake of yours. We let these three rounds run 10,000 times. In 3,201 runs
all three were different, in 5,393 two were the same, and in 1,406, one run of seven, all three were. The reason: a small
map has room for eight entries, and here only five places are taken. When the random start falls on an empty place, Go
goes on to the next city it finds, and that is Pune. So about every second walk starts there.

Why would anybody want that? Before Go 1.0 (2012), nobody had promised an order either. But on one kind of computer it
was usually the same every time, so people wrote code that depended on it without noticing. The code worked for its
author, then broke on another machine. So since Go 1.0 the order is random even on your own computer. Such a mistake
shows on day one, and not a year later in **production** (the real system that real users depend on). It also leaves
Go's team free to improve maps: in Go 1.24 (2025) they moved to a faster inner design.

One exception, so it does not confuse you: `fmt.Println` of a whole map prints the keys **sorted**. We printed
`map[string]int{"Pune": 3, "Delhi": 7, "Goa": 1}` and got `map[Delhi:7 Goa:1 Pune:3]`. That is `fmt` tidying its
output for people (since Go 1.12); a `for ... range` over the map is still random.

The lesson for your code: **never rely on map order**. When you need an order (a sorted report, a fair tie rule), make
it yourself: collect the keys into a slice and sort it, or compare explicitly.
:::

:::step{type=example title="Worked example: the quietest city"}
Which city has the fewest parcels waiting? The answer takes two steps: count the parcels of each city, then find the
smallest count (only to read, it is not in your folder):

```go
func QuietestCity(parcels []Parcel) string {
	counts := map[string]int{}
	for _, p := range parcels {
		counts[p.City]++
	}
	best, fewest := "", 0
	for city, n := range counts {
		if best == "" || n < fewest || (n == fewest && city < best) {
			best, fewest = city, n
		}
	}
	return best
}
```

1. The first loop counts into a map. `counts[p.City]++` works from the first parcel on, because a missing city reads
   as `0`.
2. The second loop walks the map and keeps the best city so far. `for city, n := range counts` gives each key with its
   value, and `best, fewest = city, n` sets two variables at once. On the first lap `best == ""` is true: there is
   nothing to compare with yet, so the first city is taken.
3. `n == fewest && city < best` is the **tie rule**. `<` compares two strings like a dictionary does, letter by letter
   by their Unicode numbers (chapter 5), so `"Agra" < "Pune"` is `true`. Of two cities with the same count, the one that
   sorts first wins, and the answer is the same **whatever order** the map hands out its keys.

What happens without the tie rule? We took it out and gave the function one parcel for Pune, one for Agra and two for
Goa. Pune and Agra are equal. In 20 calls, Pune came out 16 times and Agra 4 times. A report that changes when nothing
has changed is a bug, even though every single answer looks reasonable.
:::

:::step{type=task task=count_by_item title="Your turn: count per item" file="10-maps-and-structs/orders.go" line="4-13"}
The depot has a counter that sells boxes, tape and labels. In `orders.go`, each `Order` is one line on a receipt: an
`Item`, and a `Qty` (quantity, how many of it were sold).

`CountByItem(orders)` gives a map from each item to how many of it were sold in total:

- `run.go` has three receipt lines: two boxes, one tape, and one more box. The answer is `map[box:3 tape:1]`.
- No orders at all give an empty map, not `nil`.

The worked example counted parcels, one at a time. Here one receipt line can stand for several boxes. What has to go into
the map for each line?

```bash run
cd /workspace/10-maps-and-structs && go run run.go
```

The line should begin with `map[box:3 tape:1]`. For the second case, add `fmt.Println(orders.CountByItem(nil) == nil)` to
`run.go`, as in chapter 9. It should say `false`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- `var counts map[string]int` makes a `nil` map. Reading from it works (it reads as empty), but the first write panics:
  `panic: assignment to entry in nil map`. A map must be made before you store anything in it, with `map[string]int{}`
  or with `make(map[string]int)`; both do the same.
- `map[box:2 tape:1]` means that you counted the receipt lines instead of what was sold.
:::

:::step{type=predict title="Guess first"}
:::question
Two items both sold 3. Without a tie rule, which one does a loop over the map pick?
:::
- [ ] Always the one that was added to the map first
- [x] Either, and it can change from run to run
- [ ] Always the one whose name sorts first
:::explain
Map order is random, so the one that comes first in this walk wins. A tie rule makes the answer the same every time.
:::
:::

:::step{type=task task=busiest title="Your turn: the best seller" file="10-maps-and-structs/orders.go" line="15-19"}
`Busiest(orders)`, in the same file, gives the name of the best seller: the item with the biggest total quantity.

- Two boxes, one tape and one more box give `"box"`.
- On a tie, the name that sorts first wins: three tapes and three labels give `"label"`.
- No orders give `""`.

You have already written half of it: `CountByItem` is a function that you can call. The worked example looked for the
smallest count, and you need the biggest. So look at its long condition once more: which parts must change, and is the
part for the first lap still needed?

```bash run
cd /workspace/10-maps-and-structs && go run run.go
```

The line should now be `map[box:3 tape:1] box`. There is no tie in `run.go` yet, so add one to its `main`, with the two
items in both orders:

```go
fmt.Println(orders.Busiest([]orders.Order{{Item: "tape", Qty: 3}, {Item: "label", Qty: 3}}))
fmt.Println(orders.Busiest([]orders.Order{{Item: "label", Qty: 3}, {Item: "tape", Qty: 3}}))
```

(Inside a list of orders Go knows what each item is. So `{Item: "tape", Qty: 3}` may stand there without the name of its
type in front, as in `run.go`.)

Run it five or six times. Both lines must say `label` every time. Why two lines? One line alone can be right by luck. We
ran an answer without a tie rule 40 times: the first line said `label` 32 times, the second one only 5 times.

Then press **Check**. It asks about every list of orders 100 times, so an answer that depends on the random order is
caught, like Pune and Agra above.
:::

:::step{type=try title="A function is a value too" file="10-maps-and-structs/rules.go" line="18-46"}
Three parcels stand at the depot, and you want them in order. In which order? By weight, by number, by how far they have to
go? `slices.Sort` cannot know that. We gave it a slice of parcels, and Go refused, because `<` does not work for structs:
`Parcel does not satisfy cmp.Ordered` (chapter 9's constraint). Such a sort needs a **rule** from you, and in Go a rule is
a function. Open `rules.go`. This is the first one:

```go
func byWeight(a, b Parcel) int {
	return cmp.Compare(a.Weight, b.Weight)
}
```

It answers one question: which of two parcels comes first? A negative number means `a`, a positive number means `b`, and 0
means that it does not matter. `cmp.Compare` gives such a number for two numbers or two strings. Now see how `main` uses
the rule, in line 38:

```go
slices.SortFunc(parcels, byWeight)
```

There are no brackets behind `byWeight`. The function is not called here, it is **handed over**, and `SortFunc` calls it as
often as it needs to. (With brackets, `byWeight()`, Go says `not enough arguments in call to byWeight`.) So a function is a
value, like a number or a text: you can pass it on, or keep it in a variable. It has a type as well, here
`func(a, b Parcel) int`.

A function that you need in one place only needs no name. You write it right there:

```go
km := map[string]int{"Pune": 150, "Goa": 590, "Agra": 1200}
slices.SortFunc(parcels, func(a, b Parcel) int {
	return cmp.Compare(km[a.City], km[b.City])
})
```

```bash run
cd /workspace/10-maps-and-structs && go run rules.go
```

```text
[{P-101 12 Pune} {P-102 4 Agra} {P-103 7 Goa}]
[{P-102 4 Agra} {P-103 7 Goa} {P-101 12 Pune}]
[{P-101 12 Pune} {P-103 7 Goa} {P-102 4 Agra}]
```

The second line is sorted by weight. The third is sorted by the way from Mumbai, in kilometres.

Now look at the function without a name once more. It uses `km`, but `km` is not one of its parameters. It belongs to
`main`. A function that is written inside another one may use the variables around it. Such a function is called a
**closure**: it closes over them and takes them along, wherever it goes. The very first line of `main` shows how far that
reaches:

```go
func numbersAfter(last int) func() string {
	return func() string {
		last++
		return fmt.Sprintf("P-%d", last)
	}
}

nextID := numbersAfter(100)
```

`numbersAfter` **gives back a function**. Its result type is `func() string`: takes nothing, gives a string. `main` calls
`nextID()` three times and gets `P-101`, `P-102` and `P-103`. The call `numbersAfter(100)` was over long before, and still
the closure has its `last` and counts on with it. Nobody else can reach that `last`. We made two counters, `x` after 100
and `y` after 500, and called `x()`, `x()`, `y()`, `x()`. We got `P-101 P-102 P-501 P-103`: each has a number of its own.

Now you: at the end of `main`, sort the parcels by their ID, with a function that has no name, and print them. The list is
back in its first order.

You will see functions as values again and again: in chapter 15 to order a report, in chapter 16 to start work that runs
side by side, and in every web server that is written in Go.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `counts["nobody"]` give for a `map[string]int` without that key?
:::
- [x] `0`
- [ ] `nil`
- [ ] Nothing, it panics
:::explain
A missing key gives the value type's zero value. Use `v, ok := m[k]` to tell "missing" from "really 0".
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`p := Parcel{ID: "P-1", Weight: 4}` makes a parcel. What does `fmt.Printf("%+v\n", p)` print?
:::
- [ ] `{P-1 4}`
- [ ] `Parcel{ID: "P-1", Weight: 4}`
- [x] `{ID:P-1 Weight:4 City:}`
:::explain
`%+v` prints every field with its name. `City` was left out, so it holds its zero value, the empty string, and nothing
stands behind its colon.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why is map order random in Go?
:::
- [ ] Because a random start makes the walk through a map faster
- [x] So that code which wrongly depends on the order breaks early
- [ ] Because a map does not store its keys, only their hash numbers
:::explain
Go could walk a map the same way every time. The random start was added on purpose: order is not part of what a map
promises, and a mistake that you see on the first day is cheap to repair.
:::
:::

:::step{type=deep-dive title="Go deeper: sorted keys, struct literals and maps of structs"}
**Sorted keys.** `keys := slices.Sorted(maps.Keys(totals))` gives the keys in order, for reports that must be stable
(the `maps` and `slices` packages, Go 1.23 and later). We ran it on the three cities: `[Delhi Goa Pune]`.

**Struct literals.** `Parcel{ID: "P-1", Weight: 4}` names its fields, so adding a field later breaks nothing; missing
fields get zero values (here `City` is `""`). `Parcel{"P-1", 4, "Pune"}` without names also works, but it must list every
field in order. With one missing, Go says `too few values in struct literal of type Parcel`, and that is what happens to
all your old lines when somebody adds a field.

**Functions that make a struct.** Some languages have constructors, special code that runs for every new object. Go has only
a habit: a function whose name begins with `New` makes the value, and refuses a bad one. We wrote
`func NewParcel(weight int, city string) (Parcel, error)` with a test for 1 to 50 kg inside. `NewParcel(12, "Pune")` gave
the parcel, and `NewParcel(500, "Pune")` gave the error `weight 500 is not from 1 to 50 kg`.

**Maps of structs.** `byID := map[string]Parcel{}` looks parcels up by ID. You cannot change a field inside the map:
`byID["P-1"].Weight = 5` gives `cannot assign to struct field byID["P-1"].Weight in map`. Take the parcel out, change it
and put it back: `p := byID["P-1"]`, then `p.Weight = 5`, then `byID["P-1"] = p`. (Or store pointers, chapter 11.)
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make maps, read missing keys safely, and tell "missing" from zero with `v, ok :=`.
- Count with `counts[key] += n`, starting from the zero value.
- Define structs, read and change fields, and print them with `%+v`.
- Explain why map order is random, and write tie rules that make answers stable.
- Hand a function over as a value, sort by any rule with `slices.SortFunc`, and say what a closure takes along.

:::photo{src="/lesson-images/go/go-10-notes.webp" alt="Handwritten notes about Go maps and structs: a map looks things up by key, a missing key gives the zero value, v comma ok, counts of key plus equals n, map order is random on purpose, a tie rule makes it fair, struct groups fields" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 11: pointers, and why a function cannot make your parcel heavier.
:::
