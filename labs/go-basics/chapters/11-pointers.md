:::step{type=story title="Why can a function not make your parcel heavier?"}
Parcel has a function that adds a 2 kg box to a parcel. Inside the function, the weight goes from 4 to 6. Back outside,
the parcel still weighs 4. The function did its job, printed proof of it, and the parcel never changed.

Where did the 2 kg go? The answer is the single most important idea about data in Go: when you pass a value to a
function, Go hands over a **copy**. To change the original, you need its **address**: a **pointer**. Pointers sound
scary; by the end of this chapter they will be one small `&` and one small `*`.

:::mission
Fix a wallet whose `Deposit` never changes the balance, then write `Swap`, which exchanges two values through their
addresses.
:::
:::

:::step{type=try title="The box that vanished" file="11-pointers/copy.go" line="12-30"}
Open `copy.go`:

```go
func addBox(p Parcel) {
	p.Weight += 2
	fmt.Println("inside addBox:", p.Weight)
}

func addBoxReally(p *Parcel) {
	p.Weight += 2
}
```

```bash run
cd /workspace/11-pointers && go run copy.go
```

```text
inside addBox: 6
after addBox: 4
after addBoxReally: 6
6 {6} true
```

Follow the parcel through `main`, one line at a time:

| Line | Code | What happens | `parcel.Weight` after |
|---|---|---|---|
| 22 | `parcel := Parcel{Weight: 4}` | the real parcel is made | 4 |
| 23 | `addBox(parcel)` | `p` is a **copy**; the copy becomes 6 (line 14 prints `6`); the copy is thrown away when the function ends | 4 |
| 24 | print | `after addBox: 4` | 4 |
| 26 | `addBoxReally(&parcel)` | `p` is the parcel's **address**; `p.Weight += 2` changes the real parcel | 6 |
| 27 | print | `after addBoxReally: 6` | 6 |

`&parcel` (line 26) means "the address of `parcel`": where in the computer's memory it is stored. Every value in a
running program sits at some numbered place in memory, its **address**. A value that holds an address is called a
**pointer**. The parameter type `*Parcel` (line 17) means "a pointer to a `Parcel`".

The same copying happens for every type, not only structs. We tried `func reset(n int) { n = 0 }` on `x := 5`: after
`reset(x)`, `x` was still `5`. Slices and maps have a small surprise of their own: two steps from here
you run it.
:::

:::step{type=concept title="& and *" file="11-pointers/copy.go" line="29-30"}
A pointer is like this signpost: it is not the town, it tells you where the town is. Follow it, and you reach the
real place, so whatever you change there, everyone else who follows the sign will see.

:::photo{src="/lesson-images/go/signpost.webp" alt="A green finger signpost on a grass verge, with arms pointing to Shipton-on-Cherwell, Tackley, Oxford and the town centre" credit="Jaggery" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File:Directions_and_distances_signpost,_Woodstock_-_geograph.org.uk_-_4533617.jpg"}
A signpost in Woodstock: it points at places, it is not the places.
:::

Two small symbols are all there is:

- `&parcel` means "the address of parcel": a **pointer**, of type `*Parcel`.
- `*ptr` means "the value at that address". For structs, Go lets you skip it: `ptr.Weight` is short for
  `(*ptr).Weight`.

The last line of the output (line 30) shows all three: `ptr.Weight` is 6, `*ptr` is the whole parcel `{6}`, and
`ptr == &parcel` is `true`, because it points at the very same parcel. Two pointers are equal when they hold the same
address.

The star has two jobs, which confuses everyone at first, so here they are side by side:

| Where the `*` is | Example | Meaning |
|---|---|---|
| in a type | `p *Parcel`, `n *int` | "a pointer to a Parcel", "a pointer to an int" |
| in front of a value | `*ptr`, `*n = 0` | "the value at this address": read it, or write to it |

And `&` has one job: `&x` gives the address of `x`. We printed the types: `&q` for an int `q` is `*int`.

Copies are the safe default: a function cannot change your data behind your back. Pointers are how you say "yes, you
may change this one".

:::picture{name="envelope-address"}
A pointer is an address: whoever has it can find the real house.
:::

:::

:::step{type=try title="One more parcel for the van" file="11-pointers/grow.go" line="8-24"}
And slices and maps? They are copied too, but such a copy is small: it only says where the items are. So a function that
gets your slice can change its items (chapter 9), and a function that gets your map can change what is stored in it. We
tried both in one function, with `counts["Goa"] = 9` and `weights[0] = 9`: the caller's map and the caller's slice had
the 9 in them.

Then a function can surely put one more parcel into the van? Open `grow.go`. Its `addParcel` tries just that. What will
line 20 print? Say it before you run the file.

```go
func addParcel(weights []int, w int) {
	weights = append(weights, w)
	fmt.Println("inside addParcel:", weights)
}

func withParcel(weights []int, w int) []int {
	return append(weights, w)
}

func main() {
	van := []int{4, 12}
	addParcel(van, 7)
	fmt.Println("after addParcel:", van)

	van = withParcel(van, 7)
	fmt.Println("after withParcel:", van)
}
```

```bash run
cd /workspace/11-pointers && go run grow.go
```

```text
inside addParcel: [4 12 7]
after addParcel: [4 12]
after withParcel: [4 12 7]
```

Inside the function the 7 was there. Outside it is gone, like the 2 kg of the box, and for the same reason. Remember the
window from chapter 9: a slice says where its items begin, how many you can see, and how much room there is. `weights` is
the function's own copy of that window. `append` made a longer window, and line 9 stored it in the copy. The `van` in
`main` still has the old one, two parcels long.

`withParcel` shows what Go programmers do instead: it **gives the new slice back**, and the caller stores it (line 22).
You know this shape. `append` itself works like that, and now you see why you always write `x = append(x, ...)`.

So the rule has two halves. A change to an **item** reaches the caller. A change to the **length** does not, so a function
that makes a slice longer gives it back. (A map has no such second half: a new key that a function puts into your map is
there for you too.)
:::

:::step{type=concept title="Methods with a pointer receiver"}
A **method** is a function that belongs to a type. Before its name it has a **receiver** in brackets: the value that it
works on. Here are two methods of a type `Wallet` (chapter 12 does a lot more with methods):

```go
func (w Wallet) Show() int     { return w.Balance }   // a copy: fine for reading
func (w *Wallet) Add(n int)    { w.Balance += n }     // a pointer: needed to change it
```

You call a method with a dot on a value, like a field: `w.Show()`. The receiver works exactly like a parameter, so the
same copy rule applies:

- `(w Wallet)`: the method gets a **copy** of the wallet. Fine for reading; changes are lost.
- `(w *Wallet)`: the method gets the wallet's **address**, so changes reach the real wallet.

Use a pointer receiver when a method **changes** the value. Go calls pointer methods on ordinary variables for you:
`w.Add(50)` becomes `(&w).Add(50)` automatically, so the caller's code looks the same either way.
:::

:::step{type=task task=deposit title="Your turn: fix Deposit" file="11-pointers/wallet.go" line="9-12"}
`wallet.go` holds a wallet with a balance in rupees. `run.go` starts it with 100, then deposits 50 and 25. That should
make 175:

```bash run
cd /workspace/11-pointers && go run run.go
```

```text
100
1 2
```

The first line still says 100, although the sum inside `Deposit` is right. So whose balance grows there? Find out, and
repair it with the smallest change you can: one character is enough. Then run the file again; the first line should be
`175`.

The usual slips, each one tried on this lab's machine:

- `syntax error: unexpected * in parameter list; possibly missing comma or )` means that a star stands behind a type's
  name. That is how C writes it. In Go, the star comes before the type.
- `invalid operation: cannot indirect w.Balance (variable of type int)` means that you put a star in front of
  `w.Balance`. A star follows an address, and the balance is an ordinary number.

Then press **Check**. It also deposits into an empty wallet that was made with `&Wallet{}`.
:::

:::step{type=example title="Worked example: double a number in place"}
A function that doubles the caller's own number (only to read, it is not in your folder):

```go
func Double(n *int) {
	*n = *n * 2
}

x := 21
Double(&x)
// x is now 42
```

1. The parameter is `*int`: the address of an int.
2. On the right of `=`, `*n` reads the value at that address (21); on the left, `*n = ...` writes back to it (42).
3. The caller passes `&x`. Inside `Double`, `n` is a copy of the **address**, but a copy of an address still leads
   to the real `x`. We ran these lines: `x` became `42`.
:::

:::step{type=predict title="Guess first"}
:::question
`a := &Parcel{Weight: 4}` makes a parcel and keeps its address. Then come `b := a` and `b.Weight = 9`. What is `a.Weight`
now?
:::
- [ ] `4`
- [x] `9`
- [ ] `0`
:::explain
`b := a` copies the address, not the parcel. Both lead to the same parcel, so a change through `b` is there for `a` too.
Without the `&`, `a` would hold a parcel itself, `b := a` would copy the whole parcel, and `a.Weight` would stay `4`.
:::
:::

:::step{type=task task=swap title="Your turn: swap two values" file="11-pointers/wallet.go" line="14-16"}
`Swap(a, b *int)`, in the same file, lets two numbers change places:

- With `x, y := 1, 2`, after `Swap(&x, &y)`, `x` is 2 and `y` is 1.
- `Swap(&x, &x)`, a number with itself, leaves `x` as it was.

`Double` read one number and wrote it back. Here you have two, and there is a trap: as soon as you have written to one of
them, its old number is gone. How do you keep it until you need it?

```bash run
cd /workspace/11-pointers && go run run.go
```

The second line should read `2 1`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Still `1 2`: you exchanged `a` and `b` themselves. They are the function's own copies of the two addresses, so nothing
  moves outside. Work on what they point to.
- `2 2`: the first number was overwritten before anybody had read it. Keep it in a variable of its own first, or write
  both in one line, like `best, fewest = city, n` in chapter 10: Go works out the whole right side of `=` before it
  writes anything.
- A clever trick that some people know, `^` (exclusive or) three times, works for two different numbers, but
  `Swap(&z, &z)` turns `z` from 5 into `0`. That is why Check tries it.
:::

:::step{type=try title="A pointer to nothing" file="11-pointers/nilptr.go" line="12-16"}
A pointer that points at nothing is `nil`. `nilptr.go` makes one and then asks it for a weight:

```go
var p *Parcel
fmt.Println(p == nil)
fmt.Println(p.Weight)
```

```bash run
cd /workspace/11-pointers && go run nilptr.go
```

```text
true
panic: runtime error: invalid memory address or nil pointer dereference
[signal SIGSEGV: segmentation violation code=0x1 addr=0x0 pc=0x499e91]
```

Line 13, `var p *Parcel`, makes a pointer without giving it an address, so it starts at the zero value for
pointers: `nil`. Line 14 prints `true`. Line 15 asks the parcel at address `nil` for its weight, and there is no
parcel there.

The panic line, **nil pointer dereference**: to **dereference** a pointer is to follow it to the value it points at.
The second line is lower level: `SIGSEGV` (a **segmentation violation**) is the operating system's signal for "this
program touched memory it may not touch", and `addr=0x0` says it tried address 0, where `nil` points. Then comes the
usual stack trace, naming `nilptr.go:15`.

This is one of the most common panics in Go programs, and the fix is always the same idea: check `if p == nil` before
using a pointer you were handed, or make sure it never is nil.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is the type of `&parcel`, when `parcel` is a `Parcel`?
:::
- [x] `*Parcel`
- [ ] `&Parcel`
- [ ] `Parcel`
:::explain
`&` takes an address; the type of an address of a `Parcel` is written `*Parcel`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
When should a method have a pointer receiver?
:::
- [ ] Always: a method cannot be called without one
- [x] When it changes the value it is called on
- [ ] Never: a method with a value receiver can do the same
:::explain
A value receiver works on a copy, and its changes are lost. A method that only reads is fine with either.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `p.Weight` do when `p` is a nil `*Parcel`?
:::
- [ ] It gives 0, the zero value of an int
- [ ] It makes an empty parcel first, then gives 0
- [x] It panics
:::explain
The message is `invalid memory address or nil pointer dereference`: there is no parcel at a nil address. Check
`p == nil` first.
:::
:::

:::step{type=deep-dive title="Go deeper: new, escape analysis and when not to use pointers"}
**new.** `p := new(Parcel)` makes a zero `Parcel` and gives its address, the same as `&Parcel{}`. Printing `*p` gave
`{0}`. Since Go 1.26 (2026), `new` also takes a value: `age := new(30)` gives the address of an int that holds 30. Before
that you needed a variable first, because `&30` is not allowed.

**No pointer arithmetic.** In C, you can add a number to an address and wander through memory, a common source of
security holes. Go refuses: we tried `p = p + 1` on a `*int` and got
`invalid operation: p + 1 (mismatched types *int and untyped int)`. A Go pointer points at a real value or at nil.

**Escape analysis.** A function's own variables normally live in a short-lived area of memory called the **stack**,
cleared when the function returns. Returning `&p` for a local `p` would be a classic bug in C. In Go it is fine: the
compiler notices that the address **escapes** the function, and keeps the value in longer-lived memory, the **heap**,
instead. You can watch it decide: `go build -gcflags=-m` on our test file printed `moved to heap: p` for exactly that
function. Heap values cost a little more, because Go's **garbage collector** (the part of the runtime that frees
memory nobody uses any more) must later clean them up. That is one reason Go code passes small structs by value.

**When not to.** Slices and maps already share their items, so you rarely need a pointer to them. (A function that makes a
slice longer gives the new slice back, as in `grow.go`.) Small structs, like a `Parcel`, are cheap to copy, and a copy can
never be changed behind your back.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain that Go passes copies, so a function cannot change your value without its address.
- Use `&` to take an address and `*` to read or write through it.
- Say why a function that makes a slice longer must give it back, as `append` does.
- Choose a pointer receiver for methods that change their value.
- Recognise a nil pointer panic, and guard against it.

:::photo{src="/lesson-images/go/go-11-notes.webp" alt="Handwritten notes about Go pointers: functions get a copy, ampersand takes the address, star reads or writes through it, pointer receiver to change, a nil pointer panics, check p equals nil" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 12: methods and interfaces, and how a bike and a van can both deliver.
:::
