:::step{type=story title="How can a bike and a van share one loop?"}
Parcel's fleet has bikes and vans. A bike takes 4 minutes per kilometre; a van takes 2, plus 5 minutes per stop. One
loop has to ask every vehicle how long a delivery takes. A bike is not a van. So what type does the loop's variable
have?

Travellers meet the same problem at every border: different plugs everywhere. An adapter fits the wall socket on one
side and the device on the other, and neither needs to know about the other. Go interfaces work the same way.

:::photo{src="/lesson-images/go/travel-adapters.webp" alt="Travel plug adapters plugged into a power strip on a stone counter, charging cables leading away" credit="Grandmaster Huon" license="CC0" source="https://commons.wikimedia.org/wiki/File:Travel_adapters_in_action.jpeg"}
Travel adapters at work: anything with the right plug fits.
:::

In Java, another language, a van has to announce it: `class Van implements Deliverer`, written into the van itself. A van
written without those words can never be used as a deliverer. Go does something quieter: if a type **has the right
methods**, it **is** a deliverer. No announcement needed. Today you write more methods, and you meet Go's interfaces, the
idea the whole standard library is built on.

:::mission
Give rectangles and circles an `Area()` method, then add up the area of any mix of shapes.
:::
:::

:::step{type=try title="Two vehicles, one loop" file="12-methods-and-interfaces/deliver.go" line="8-23"}
Open `deliver.go`:

```go
type Deliverer interface {
	MinutesFor(km int) int
}

type Bike struct{}
type Van struct{ Stops int }

func (Bike) MinutesFor(km int) int  { return km * 4 }
func (v Van) MinutesFor(km int) int { return km*2 + v.Stops*5 }

func main() {
	fleet := []Deliverer{Bike{}, Van{Stops: 3}}
	for _, d := range fleet {
		fmt.Printf("%T: %d minutes for 10 km\n", d, d.MinutesFor(10))
	}
}
```

```bash run
cd /workspace/12-methods-and-interfaces && go run deliver.go
```

```text
main.Bike: 40 minutes for 10 km
main.Van: 35 minutes for 10 km
```

Line by line:

- Lines 8 to 10: `Deliverer` is an **interface**, a new type that is only a list of methods. Any type with a
  `MinutesFor(int) int` method is a `Deliverer`, automatically.
- Lines 12 and 13: two struct types. `Bike struct{}` has no fields at all (a bike needs no data here); a `Van`
  knows its number of stops.
- Lines 15 and 16 are **methods** (chapter 11): `func (v Van) MinutesFor(...)` is a function attached to `Van`, with
  `v` as its receiver, so it can read `v.Stops`. The bike's receiver, `(Bike)`, has no name because the method never
  uses it. Neither `Bike` nor `Van` mentions `Deliverer` anywhere.
- Line 19: `[]Deliverer{Bike{}, Van{Stops: 3}}` is a slice of the interface type, so it can hold both.
- Lines 20 and 21: for each one, `d.MinutesFor(10)` calls that vehicle's own version. A bike: 10 times 4 is `40`. A
  van: 10 times 2 is 20, plus 3 stops times 5 is 15, so `35`. `%T` printed the real type inside the interface value:
  `main.Bike` and `main.Van` (`main.` is the package name).
:::

:::step{type=concept title="Interfaces are satisfied implicitly"}
That quiet rule has a big consequence. Code written today can accept types written **next year, by someone else**,
without either knowing about the other. Go's standard library is full of tiny interfaces like this:

```go
type Reader interface {
	Read(p []byte) (n int, err error)
}
```

This is `io.Reader`, from the standard package `io` ("input and output"). It asks for one method: `Read` fills the
byte slice `p` and says how many bytes it filled, and whether something went wrong. Open files, network connections,
compressed streams and even plain strings (through `strings.NewReader`) all have a `Read` method like that, so one
function that takes an `io.Reader` works with all of them. Chapter 15 reads files line by line with a tool that takes
any `io.Reader`.

:::picture{name="plug-socket"}
Anything with the right plug fits the socket.
:::
:::

:::step{type=example title="Worked example: a square keeps the promise"}
`Shape` asks for one method, `Area() float64`. This is how a square becomes a `Shape` (only to read, it is not in your
folder):

```go
type Shape interface {
	Area() float64
}

type Square struct{ Side float64 }

func (s Square) Area() float64 {
	return s.Side * s.Side
}
```

1. `Square` has an `Area() float64` method, so it is a `Shape`. Nothing else to write.
2. The compiler looks when you use a `Square` as a `Shape`. We misspelled the method as `Aera`, and
   `var s Shape = Square{2}` failed to compile with this message (shortened at the start):
   `Square does not implement Shape (missing method Area)`. The method must match exactly: name, parameters and
   result type.
3. A value receiver is right here: computing an area changes nothing (chapter 11). With `(s *Square)`, only the address
   `&Square{2}` would be a `Shape`. We tried it, and `Square{2}` itself was refused:
   `Square does not implement Shape (method Area has pointer receiver)`.
:::

:::step{type=task task=areas title="Your turn: areas" file="12-methods-and-interfaces/shapes.go" line="15-19"}
`shapes.go` has two kinds of shapes, `Rect` with the fields `W` and `H`, and `Circle` with the field `R`, its radius. Both
have an `Area()` method already, but both answer 0. Make them right:

- `Rect{W: 3, H: 4}.Area()` gives `12`: width times height.
- `Circle{R: 2}.Area()` gives about `12.566`: pi times the radius times the radius. The package `math` has pi ready for
  you, as `math.Pi`.

In the worked example, the method of the square finds its side in `s.Side`. Where does each of your two methods find its
numbers?

```bash run
cd /workspace/12-methods-and-interfaces && go run run.go
```

The first line should read `12 12.566370614359172`. Then press **Check**.

The usual slip, tried on this lab's machine: `2 * math.Pi * c.R`, the formula for the distance **round** a circle.
For a radius of 2 it gives exactly the same `12.566370614359172` (r times r and 2 times r are both 4), so `run.go` looks
right. Check also tries the radii 1 and 3, where the two formulas differ, and tells you which one you wrote.
:::

:::step{type=try title="Teach fmt how to print your type" file="12-methods-and-interfaces/stringer.go" line="8-21"}
One interface is everywhere: `fmt.Stringer`, which is just `String() string`. Open `stringer.go`:

```go
func (p Parcel) String() string {
	return fmt.Sprintf("parcel %s (%d kg)", p.ID, p.Weight)
}

func main() {
	p := Parcel{ID: "P-101", Weight: 4}
	fmt.Println(p)
	fmt.Println([]Parcel{p, {ID: "P-102", Weight: 9}})
}
```

```bash run
cd /workspace/12-methods-and-interfaces && go run stringer.go
```

```text
parcel P-101 (4 kg)
[parcel P-101 (4 kg) parcel P-102 (9 kg)]
```

`fmt.Println` checks whether a value has a `String()` method, and if it does, uses it: line 19 printed
`parcel P-101 (4 kg)` instead of `{P-101 4}`. It even does it for each item of a slice (line 20). You never told
`fmt` about `Parcel`; `Parcel` just happens to fit the plug.
:::

:::step{type=predict title="Guess first"}
:::question
Next you write `TotalArea(shapes []Shape)`. A year later, somebody else writes a new type `Hexagon` with an
`Area() float64` method. What must you change in `TotalArea` so that it can add up hexagons too?
:::
- [ ] Add a case for `Hexagon` to its loop
- [x] Nothing
- [ ] Add `Hexagon` to a list of allowed types in `Shape`
:::explain
`Hexagon` has the method, so it is a `Shape`, and your loop only ever asks for `Area()`. There is no list of allowed
types and no `implements` keyword.
:::
:::

:::step{type=task task=total_area title="Your turn: the total area" file="12-methods-and-interfaces/shapes.go" line="21-24"}
`TotalArea(shapes)`, in the same file, adds up the areas of any mix of shapes and rounds the sum to 2 decimals:

- `TotalArea([]Shape{Rect{3, 4}, Circle{1}})` gives `15.14`: 12 plus pi, rounded.
- `TotalArea(nil)`, no shapes at all, gives `0`.

Your loop meets rectangles and circles in one slice. Does it have to find out which is which? And where does the rounding
belong, inside the loop or after it? (Chapter 3 rounded to one decimal, with 10. For two decimals the number is 100.)

```bash run
cd /workspace/12-methods-and-interfaces && go run run.go
```

The second line should read `15.14`. Then press **Check**. It also brings a square along, a kind of shape that your file
has never heard of.

The usual slips, both tried on this lab's machine:

- `15.141592653589793`: the sum is right, but it is not rounded yet.
- Rounding every area before you add it: two circles of radius 2 then give `25.14`, but together they have `25.13`. Every
  rounding loses a little, so round once, at the end.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is a method in Go?
:::
- [ ] A function inside a class
- [ ] A function that only its own package can call
- [x] A function with a receiver
:::explain
Go has no classes. The receiver in `func (v Van) MinutesFor(...)` attaches the function to `Van`. Who may call it depends
on its first letter, as for every function (chapter 2).
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `fmt.Println(p)` print when `p` has a `String() string` method?
:::
- [x] What `String()` returns
- [ ] The values of its fields in curly brackets
- [ ] The word `String()` and then its fields
:::explain
`fmt` looks whether the value is a `fmt.Stringer`. If it is, `fmt` calls its `String()` method and prints the result.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
Why are small interfaces, like `io.Reader` with one method, so useful?
:::
- [ ] The compiler turns them into faster code
- [x] Many different types fit them
- [ ] A type can satisfy only one interface, so it should be small
:::explain
The fewer methods an interface asks for, the more types have them all. So one function that takes an `io.Reader` works with
files, network connections and strings. A type can satisfy any number of interfaces at the same time.
:::
:::

:::step{type=deep-dive title="Go deeper: type switches, embedding and any"}
**Type switches.** `switch v := d.(type) { case Van: ...; case Bike: ... }` asks which **concrete type** (the real
type, like `Van`) is inside an interface value. We ran it on a `Deliverer` holding `Van{Stops: 3}`: it took the `Van`
case, where `v` is a real `Van`, and printed `a van with 3 stops`.

**Embedding.** `type ExpressVan struct { Van }` puts a `Van` inside, without a field name, and the express van gets
all of `Van`'s methods for free: `ExpressVan{Van{Stops: 1}}.MinutesFor(10)` gave `25`. This is Go's answer to
**inheritance** (a class taking over another class's code, in Java or Python): Go builds bigger types out of smaller
ones instead, which is called **composition**.

**A nil interface.** An interface variable with nothing in it is `nil`: `var nothing Deliverer` then
`nothing == nil` gave `true`. Calling a method on it panics, like chapter 11's nil pointer.

**any.** `any` is the interface with no methods, which every type satisfies. `fmt.Println(a ...any)` accepts anything
because of it (the three dots mean "as many as you like"). Use it sparingly: you lose the compiler's help.

**Why it matters for real programs.** Because interfaces are satisfied quietly, a test (chapter 17) can hand your
code a fake delivery service, a fake clock or a fake file with the same methods, and your code cannot tell the
difference. That is a big part of why Go code is easy to test.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write methods with value or pointer receivers.
- Define interfaces as lists of methods, satisfied implicitly by any type that has them.
- Put different types in one slice of an interface type, and let each answer in its own way.
- Make your types print nicely with a `String()` method.

:::photo{src="/lesson-images/go/go-12-notes.webp" alt="Handwritten notes about Go methods and interfaces: a method has a receiver, an interface is a list of methods, no implements keyword, have the methods and you fit, small interfaces fit many types, String method for printing" ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 2. Parcel's data has shape now: slices, strings, maps, structs, pointers and interfaces. Next,
Part 3: real programs, starting with errors in depth.
:::
