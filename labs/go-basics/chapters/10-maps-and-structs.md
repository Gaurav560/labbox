:::step{type=story title="Why does a map change its order every time?"}
A **map** is Go's lookup table: you store a value under a **key** (chapter 9 used one as a set) and find it again
by that key. Put five cities into a Go map, then walk through it three times, printing the keys. You would expect the
same order three times. We ran it twice on this lab's machine:

```text
round 1: Pune Delhi Goa Kochi Agra
round 2: Delhi Goa Kochi Agra Pune
round 3: Pune Delhi Goa Kochi Agra
```

```text
round 1: Kochi Agra Pune Delhi Goa
round 2: Pune Delhi Goa Kochi Agra
round 3: Pune Delhi Goa Kochi Agra
```

The order changes from round to round and from run to run (sometimes two rounds happen to match). It is not even
the order the cities were written in. That is not a bug: Go's designers **made it random on purpose**. By the end of this chapter you will know why, and how the counter at Parcel's depot finds its best
seller fairly, every single time.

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
called **hash tables**, and why their order has nothing to do with the order you added things.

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
the fields usable from other packages (chapter 2's rule). Run the file:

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
  **struct literal**.
- Line 16: `fmt.Println` shows only a struct's values, in curly brackets: `{P-101 4 Pune}`.
- Line 17: `%+v` (chapter 6) adds the field names: `{ID:P-101 Weight:4 City:Pune}`.
- Lines 18 and 19: `p.Weight` reads one field with a dot, and `p.Weight = 5` changes it: `5`.
- Lines 21 to 26, the map: Pune went from 3 to 4, Goa is missing so it reads as `0`, the `ok` form says `0 false`
  (really missing), and `len(waiting)` is `2`: reading `"Goa"` did not add it.
:::

:::step{type=try title="The random order" file="10-maps-and-structs/order.go" line="9-16"}
Now the puzzle. Open `order.go` and run it a few times:

```bash run
cd /workspace/10-maps-and-structs && go run order.go
```

Your order will likely differ from the ones above, and from your own last run. Go deliberately starts each walk
through a map at a random place. Before Go 1.0 (2012), the order was not promised but was usually the same on a given machine, and
programmers kept writing code that accidentally depended on it. That code then broke when a map grew, or when Go's map
code changed. So from Go 1.0 on, the order is randomised: such bugs show up on day one, on the programmer's own
machine, not in **production** (the real system that real users depend on) a year later. Go's map code did change
again, in Go 1.24 (2025), when it moved to a faster inner design; code that relied on order would have broken then.

One exception, so it does not confuse you: `fmt.Println` of a whole map prints the keys **sorted**. We printed
`map[string]int{"Pune": 3, "Delhi": 7, "Goa": 1}` and got `map[Delhi:7 Goa:1 Pune:3]`. That is `fmt` tidying its
output for people (since Go 1.12); a `for ... range` over the map is still random.

The lesson for your code: **never rely on map order**. When you need an order (a sorted report, a fair tie rule), make
it yourself: collect the keys into a slice and sort it, or compare explicitly.
:::

:::step{type=example title="Worked example: the heaviest city"}
```go
func HeaviestCity(parcels []Parcel) string {
	totals := map[string]int{}
	for _, p := range parcels {
		totals[p.City] += p.Weight
	}
	best, bestKg := "", 0
	for city, kg := range totals {
		if kg > bestKg || (kg == bestKg && city < best) {
			best, bestKg = city, kg
		}
	}
	return best
}
```

1. Count into a map: `totals[p.City] += p.Weight`, starting from the zero value.
2. Walk the map, keeping the best so far. `for city, kg := range totals` gives each key and its value.
   `best, bestKg = city, kg` sets two variables at once.
3. The tie rule `city < best`: `<` on two strings compares them like a dictionary, letter by letter by their Unicode
   numbers (chapter 5), so `"Agra" < "Pune"` is `true`. The name that sorts first wins a tie, and the answer is the
   same **whatever order** the map hands out the keys.

Without the tie rule, a tie gives a different winner depending on the walk. We tried exactly that, with `poha` and
`bun` both at 3, calling the function 20 times: `poha` won 16 times and `bun` 4 times. A report that changes when
nothing changed is a bug, even though every single answer looks reasonable.
:::

:::step{type=task task=count_by_item title="Your turn: count per item" file="10-maps-and-structs/orders.go" line="4-13"}
Open `orders.go` (the depot counter's sales). Each `Order` is one line on a receipt, with an `Item` and a `Qty`
(quantity, how many). Make `CountByItem(orders)` return a map from each item to its total quantity. No orders give an
empty map, not `nil`.

For the sales in `run.go`, two boxes, one tape and one more box, the answer is `map[box:3 tape:1]`.

Your steps, in words:

1. Make an empty map, `map[string]int{}` (or `make(map[string]int)`, which does the same).
2. Loop over the orders and add each order's `Qty` to the entry for its `Item`.
3. Return the map.

```bash run
cd /workspace/10-maps-and-structs && go run run.go
```

Then press **Check**.

The usual slip, tried on this lab's machine: `var counts map[string]int`. That is a `nil` map. Reading it works (a
nil map reads as empty), but the first write panics: `panic: assignment to entry in nil map`. A map must be made
before you store anything in it.
:::

:::step{type=predict title="Guess first"}
:::question
Two items both sold 3. Without a tie rule, which one does a loop over the map pick?
:::
- [ ] Always the first one added
- [x] Either, and it can change from run to run
:::explain
Map order is random, so whichever comes first in this walk wins. A tie rule makes it fair and repeatable.
:::
:::

:::step{type=task task=busiest title="Your turn: the best seller" file="10-maps-and-structs/orders.go" line="15-19"}
In `orders.go`, make `Busiest(orders)` return the item with the biggest total quantity. On a tie, the name that sorts
first wins. No orders give `""`.

Your steps, in words:

1. Call your own `CountByItem(orders)` to get the totals.
2. Walk the map with the worked example's pattern: a best name and a best count, replaced when a count is bigger,
   **or** equal with a name that sorts first.
3. Return the best name. With no orders, the map is empty, the loop never runs, and `""` comes back by itself.

```bash run
cd /workspace/10-maps-and-structs && go run run.go
```

The line should end with `box`. Then press **Check**. The check calls it 20 times per case, so a tie rule that depends
on map order will be caught, like the `poha` and `bun` run above.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `counts["nobody"]` give for a `map[string]int` without that key?
:::
- [ ] A panic
- [x] `0`
- [ ] `nil`
:::explain
A missing key gives the value type's zero value. Use `v, ok := m[k]` to tell "missing" from "really 0".
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
How do you print a struct with its field names?
:::
- [ ] `fmt.Println(p)`
- [x] `fmt.Printf("%+v\n", p)`
:::explain
`%+v` adds the names: `{ID:P-101 Weight:4 City:Pune}`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why is map order random in Go?
:::
- [ ] Because maps are slow
- [x] So code that wrongly depends on the order breaks early, where you can see it
:::explain
The randomness is deliberate: order is not part of what a map promises.
:::
:::

:::step{type=deep-dive title="Go deeper: sorted keys, struct literals and maps of structs"}
**Sorted keys.** `keys := slices.Sorted(maps.Keys(totals))` gives the keys in order, for reports that must be stable
(the `maps` and `slices` packages, Go 1.23 and later). We ran it on the three cities: `[Delhi Goa Pune]`.

**Struct literals.** `Parcel{ID: "P-1", Weight: 4}` names its fields, so adding a field later breaks nothing; missing
fields get zero values (here `City` is `""`). `Parcel{"P-1", 4, "Pune"}` without names also works, but must list every
field in order, and breaks when a field is added.

**Maps of structs.** `byID := map[string]Parcel{}` looks parcels up by ID. To change one, take it out, change it and
put it back (or store pointers, chapter 11).
:::

:::step{type=recap title="What you can do now"}
You can now:

- Make maps, read missing keys safely, and tell "missing" from zero with `v, ok :=`.
- Count with `counts[key] += n`, starting from the zero value.
- Define structs, read and change fields, and print them with `%+v`.
- Explain why map order is random, and write tie rules that make answers stable.

:::photo{src="/lesson-images/go/go-10-notes.webp" alt="Handwritten notes about Go maps and structs: a map looks things up by key, a missing key gives the zero value, v comma ok, counts of key plus equals n, map order is random on purpose, a tie rule makes it fair, struct groups fields" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 11: pointers, and why a function cannot make your parcel heavier.
:::
