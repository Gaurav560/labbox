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

:::step{type=concept title="Interfaces are satisfied implicitly" file="12-methods-and-interfaces/deliver.go" line="12-19"}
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

Try it with the fleet. "Next year" is now, and Parcel buys drones. A drone needs 1 minute for each kilometre, and 3 more
for take-off and landing. In `deliver.go`, write the type under `Van` in line 13, `type Drone struct{}`, and put a
`Drone{}` behind the van in the slice. Nothing else yet. Run it:

```bash run
cd /workspace/12-methods-and-interfaces && go run deliver.go
```

```text
# command-line-arguments
./deliver.go:20:46: cannot use Drone{} (value of struct type Drone) as Deliverer value in array or slice literal: Drone does not implement Deliverer (missing method MinutesFor)
```

Go looked at the list of methods and found nothing on the side of the drone. Now write its method under the one of the
van. The bike's line shows you the shape: the receiver, the name, the parameter, the result. Leave the loop alone, and
run it again:

```text
main.Bike: 40 minutes for 10 km
main.Van: 35 minutes for 10 km
main.Drone: 13 minutes for 10 km
```

The loop was written before there were any drones, and it works with them. You have just written a method, and your type
has kept a promise without a word about it.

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

:::step{type=task task=areas title="Your turn: areas" file="12-methods-and-interfaces/shapes.go" line="15-18"}
`shapes.go` has two kinds of shapes: `Rect` with the fields `W` and `H`, and `Circle` with the field `R`, its radius. The
rectangle has an `Area()` method already, but it answers 0. The circle has none. See what Go says to that, before you
write anything:

```bash run
cd /workspace/12-methods-and-interfaces && go run run.go
```

```text
# command-line-arguments
./run.go:13:66: shapes.Circle{…}.Area undefined (type shapes.Circle has no field or method Area)
./run.go:14:71: cannot use shapes.Circle{…} (value of struct type shapes.Circle) as shapes.Shape value in array or slice literal: shapes.Circle does not implement shapes.Shape (missing method Area)
```

Two messages with one cause. Line 13 calls a method that nobody has written. Line 14 puts a circle into a slice of
shapes, and without `Area()` a circle is no `Shape`. Make both types right:

- `Rect{W: 3, H: 4}.Area()` gives `12`: width times height. The method's first line is there. You write what it gives back.
- `Circle{R: 2}.Area()` gives about `12.566`: pi times the radius times the radius. Here you write the **whole** method,
  under its TODO. The package `math` has pi ready for you, as `math.Pi`. This file does not import it yet.

In the worked example, the method of the square finds its side in `s.Side`. Where does each of your two methods find its
numbers? And which part of a method's first line says to which type it belongs?

Run the file again. The first line should read `12 12.566370614359172`. The second line, `0`, is the next task. Then press
**Check**.

The usual slips, each one tried on this lab's machine:

- `method Rect.Area already declared`: you copied the rectangle's line, and its receiver is still `(r Rect)`. So the type
  `Rect` would have two methods of one name.
- `type shapes.Circle has no field or method Area, but does have unexported method area`: a small first letter. The
  interface asks for `Area`, and Go takes a name letter by letter.
- `2 * math.Pi * c.R` is the formula for the distance **round** a circle. For a radius of 2 it gives exactly the same
  `12.566370614359172` (r times r and 2 times r are both 4), so `run.go` looks right. Check also tries the radii 1 and 3,
  where the two formulas differ, and tells you which one you wrote.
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
`fmt` about `Parcel`; `Parcel` just happens to fit the plug. (The second parcel in line 20 stands there without the name
of its type. In a `[]Parcel{...}` Go knows what every item is, so you may leave the word out.)

The same method solves a problem that every real program has: a value with only a few allowed states. A parcel is at the
depot, on the van, or delivered. A text could say so, but then a typing mistake like `"deliverd"` goes through without a
word. A number could say so too, but who remembers what 2 means? Go programmers make a small type for it. Open
`status.go`:

```go
type Status int

const (
	AtDepot Status = iota
	OnTheVan
	Delivered
)

func (s Status) String() string {
	switch s {
	case AtDepot:
		return "at the depot"
	case OnTheVan:
		return "on the van"
	case Delivered:
		return "delivered"
	}
	return fmt.Sprintf("unknown status %d", int(s))
}
```

```bash run
cd /workspace/12-methods-and-interfaces && go run status.go
```

```text
at the depot 0
{P-101 on the van} false
```

- Line 8 makes a **named type**. `Status` is built on `int`, but it is a type of its own. So it can have methods, and Go
  keeps the two apart. We tried `n := 2` and `p.Status = n`, and Go refused:
  `cannot use n (variable of type int) as Status value in assignment`. On purpose it goes: `p.Status = Status(n)`.
- Lines 10 to 14 are constants (chapter 3), all of the type `Status`. **`iota`** counts the lines of such a block, from 0.
  A line that has only a name repeats what the first one says, so the three get 0, 1 and 2. Misspell one of them, and Go
  tells you at once: `undefined: Deliverd`.
- Line 34 makes a parcel without a status, so it has the zero value, 0, and that is `AtDepot`. Put the state in which
  everything begins first, and new values are right by themselves. (In line 30, the first `Status` is the name of the
  field, the second one its type.)
- Line 37 prints the whole parcel, and `fmt` finds the `String()` of the field inside it.
- Line 25 is for a number that has no name. Go does not keep such numbers out: with `p.Status = 7` we got
  `{P-101 unknown status 7} false`. The type is a great help, but it is no wall.

Now you: parcels get lost sometimes. Add `Lost` under `Delivered`, and in `main` give the parcel this status in place of
`OnTheVan`. Run it. We got `{P-101 unknown status 3} false`. The new constant has its number, but what does `String()` not
know yet? Add that too.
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

:::step{type=task task=total_area title="Your turn: the total area" file="12-methods-and-interfaces/shapes.go" line="20-23"}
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

The usual slips, each one tried on this lab's machine:

- `15.141592653589793`: the sum is right, but it is not rounded yet.
- Rounding every area before you add it: two circles of radius 2 then give `25.14`, but together they have `25.13`. Every
  rounding loses a little, so round once, at the end.
- Cutting the decimals off with `int(...)` is not rounding. One circle of radius 2 has `12.566...`, and that is nearer to
  `12.57` than to `12.56`.
- `s.Area undefined (type int has no field or method Area)`: your loop has only one name, so `s` is a position, not a shape
  (chapter 7).
:::

:::step{type=try title="What is inside?" file="12-methods-and-interfaces/inside.go" line="18-45"}
`TotalArea` never asked what it had in its hands. That is the best way to use an interface, and most of the time it is
enough. Now and then you do have to know. Parcel buys a van with a fridge, for medicine, and the driver's list should say
how cold it is. Open `inside.go`. It has three new ideas, and this is the first:

```go
type CoolVan struct {
	Van
	Degrees int
}
```

`Van` stands there without a field name. This is called **embedding**. The cool van has a whole van inside, and what the
van has, you can use as if it were the cool van's own: its field, `cool.Stops`, and its method, `cool.MinutesFor(10)`. So
a `CoolVan` is a `Deliverer`, and nobody wrote a method for it. In Java or Python, a class can take over the code of
another class, which is called **inheritance**. Go builds big types out of small ones instead: **composition**.

The second idea is the **type switch**. It asks which type is inside an interface value:

```go
func describe(d Deliverer) string {
	switch v := d.(type) {
	case Van:
		return fmt.Sprintf("a van with %d stops", v.Stops)
	case CoolVan:
		return fmt.Sprintf("a van with %d stops, cooled to %d degrees", v.Stops, v.Degrees)
	default:
		return fmt.Sprintf("no van, but a %T", v)
	}
}
```

```bash run
cd /workspace/12-methods-and-interfaces && go run inside.go
```

```text
40 minutes: no van, but a main.Bike
35 minutes: a van with 3 stops
30 minutes: a van with 2 stops, cooled to 4 degrees
12 true
"" false
```

- Under `case Van:`, `v` is a real `Van`, so you can read `v.Stops`. You could not write `d.Stops`: a `Deliverer` promises
  `MinutesFor` and nothing more.
- The cool van needs 30 minutes: 10 times 2, and 2 stops times 5. That is the van's method at work.
- A cool van **has** a van inside, but it **is** not a `Van`. We took its case out, and the third line said
  `no van, but a main.CoolVan`.

The last two lines are the third idea, **`any`**:

```go
var answer any = 12
kg, ok := answer.(int)
fmt.Println(kg, ok)
text, ok := answer.(string)
fmt.Printf("%q %v\n", text, ok)
```

`any` is the interface that asks for no method at all, so every value fits. (In chapter 9 it was the constraint that lets
every type in.) That is how `fmt.Println` can take whatever you give it: its parameter is `a ...any`, with the three dots of
chapter 7. But it has a price. Go does not know any more what is inside, so we could not even count:
`invalid operation: answer + 1 (mismatched types any and untyped int)`.

You get the value out with a **type assertion**: `answer.(int)` says "I expect an int in here". The second result, `ok`,
says whether that was right, like the comma ok of maps (chapter 10). For a wrong guess you get the zero value and `false`,
as in the last line. Leave the `ok` away, and a wrong guess ends the program:
`panic: interface conversion: interface {} is int, not string`. (`interface {}` is the old name of `any`.)

When do you need all this? Seldom. If you can, give your types a method instead of switching over them: then a new vehicle
brings its own answer along, as the drone did. And `any` switches off the help that types give you. You meet it at the
borders of a program, when the data comes from outside and could be anything.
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

:::step{type=deep-dive title="Go deeper: a nil that is not nil, and why interfaces make testing easy"}
**A nil interface.** An interface variable with nothing in it is `nil`: `var nothing Deliverer`, then `nothing == nil`
gave `true`. Calling a method on it panics, like chapter 11's nil pointer.

**The trap.** This one catches almost every Go programmer once. We gave `Van` a pointer receiver, `(v *Van)`, and wrote a
function that finds a free van, or nothing:

```go
func findVan(free bool) Deliverer {
	var v *Van
	if free {
		v = &Van{Stops: 3}
	}
	return v
}
```

`fmt.Println(findVan(false) == nil)` printed `false`. But `v` was nil! The reason: an interface value holds two things, a
type and a value. Here the type is `*Van` and the value is a nil pointer. That is not "nothing", it is an empty box with a
label on it. So `if d != nil` lets it through, and `d.MinutesFor(10)` panics behind it. The cure is short: when there is
nothing to give back, write `return nil`, the word itself. Then we got `true`. The official Go FAQ has a question about
this trap, because it hits people who write error types of their own (chapter 13): `error` is an interface too.

**Why it matters for real programs.** Because interfaces are satisfied quietly, a test can hand your code a fake delivery
service, a fake clock or a fake file with the same methods, and your code cannot tell the difference. That is a big part of
why Go code is easy to test. The "Go deeper" step of chapter 17 tests a function with a fake vehicle.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write a whole method, from its receiver to its result, and so make your own type fit an interface.
- Read an interface as a list of methods. Any type that has them all fits, without a word about it.
- Put different types in one slice of an interface type, and let each answer in its own way.
- Make your types print nicely with a `String()` method, and give things with a few states a type of their own, with `iota`.
- Build a type around another one, and ask what is inside an interface value: `switch v := d.(type)`, or `v, ok := x.(T)`.

:::photo{src="/lesson-images/go/go-12-notes.webp" alt="Handwritten notes about Go methods and interfaces: a method has a receiver, an interface is a list of methods, no implements keyword, have the methods and you fit, small interfaces fit many types, String method for printing" ai="true"}
One page of notes for this chapter.
:::

That is the end of Part 2. Parcel's data has shape now: slices, strings, maps, structs, pointers and interfaces. Next,
Part 3: real programs, starting with errors in depth.
:::
