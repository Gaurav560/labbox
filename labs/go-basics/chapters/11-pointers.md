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

:::step{type=try title="The box that vanished" file="11-pointers/copy.go" line="10-29"}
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
`reset(x)`, `x` was still `5`.
:::

:::step{type=concept title="& and *"}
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

:::step{type=concept title="Methods with a pointer receiver"}
A method can be attached to a type (chapter 12 does a lot more of this). Its **receiver** is the value it works on:

```go
func (w Wallet) Show() int     { return w.Balance }   // a copy: fine for reading
func (w *Wallet) Add(n int)    { w.Balance += n }     // a pointer: needed to change it
```

A **method** is a function with a **receiver** written in brackets before its name: `(w Wallet)` or `(w *Wallet)`.
You call it with a dot on a value, like a field: `w.Show()`. The receiver works exactly like a parameter, so the same
copy rule applies:

- `(w Wallet)`: the method gets a **copy** of the wallet. Fine for reading; changes are lost.
- `(w *Wallet)`: the method gets the wallet's **address**, so changes reach the real wallet.

Use a pointer receiver when a method **changes** the value. Go calls pointer methods on ordinary variables for you:
`w.Add(50)` becomes `(&w).Add(50)` automatically, so the caller's code looks the same either way.
:::

:::step{type=task task=deposit title="Your turn: fix Deposit" file="11-pointers/wallet.go" line="9-12"}
Open `wallet.go`. `Deposit` does not work: the balance never changes. Fix it, so that

```go
w := Wallet{Balance: 100}
w.Deposit(50)
w.Deposit(25)
```

leaves `w.Balance` at `175`. Change as little as possible: one character is enough.

Your steps, in words:

1. Run `go run run.go` first. The first line is `100`: both deposits were made on copies.
2. Look at the receiver on line 10. Is it a copy or an address?
3. Make it an address, and run again: `175`.

```bash run
cd /workspace/11-pointers && go run run.go
```

Then press **Check**. The check also deposits through a `*Wallet` made with `&Wallet{}`.
:::

:::step{type=example title="Worked example: double a number in place"}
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
`func reset(n int) { n = 0 }`, then `x := 5; reset(x)`. What is `x`?
:::
- [x] `5`
- [ ] `0`
:::explain
`reset` got a copy of 5 and zeroed the copy. To change `x`, take `n *int` and pass `&x`.
:::
:::

:::step{type=task task=swap title="Your turn: swap two values" file="11-pointers/wallet.go" line="14-16"}
In `wallet.go`, make `Swap(a, b *int)` exchange the two values: after `Swap(&x, &y)` with `x, y := 1, 2`, `x` is 2 and `y`
is 1. `Swap(&x, &x)` must leave `x` unchanged.

Your steps, in words: read both values through the pointers, then write each one through the other pointer. Go can
do both at once with two values on each side of `=`, the same form as `best, bestKg = city, kg` in chapter 10: the
right side is worked out completely before anything is written.

```bash run
cd /workspace/11-pointers && go run run.go
```

The second line should read `2 1`. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- Swapping the pointers, `a, b = b, a`, without stars: that swaps the two local copies of the **addresses**, and the
  values do not move. `x, y` stay `1 2`.
- Two separate lines, `*a = *b` then `*b = *a`: the first line already overwrote `*a`, so both become `2`: `2 2`.
  Either keep the old value in a third variable first, or do both in one line.
- A clever trick some people know, swapping with `^` (exclusive or) three times, works for two different variables,
  but `Swap(&z, &z)` turns `z` from 5 into `0`. That is why Check tries it.
:::

:::step{type=try title="A pointer to nothing" file="11-pointers/nilptr.go" line="12-16"}
A pointer that points at nothing is `nil`. Open `nilptr.go`:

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
- [ ] `Parcel`
- [x] `*Parcel`
- [ ] `&Parcel`
:::explain
`&` takes an address; the type of an address of a `Parcel` is written `*Parcel`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
When should a method have a pointer receiver?
:::
- [x] When it changes the value it is called on
- [ ] Always
- [ ] Never
:::explain
A value receiver works on a copy; changes would be lost. Reading-only methods are fine with either.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `p.Weight` do when `p` is a nil `*Parcel`?
:::
- [ ] Gives 0
- [x] Panics: nil pointer dereference
:::explain
There is no parcel at a nil address. Check `p == nil` first.
:::
:::

:::step{type=deep-dive title="Go deeper: new, escape analysis and when not to use pointers"}
**new.** `p := new(Parcel)` makes a zero `Parcel` and gives its address, the same as `&Parcel{}`. Printing `*p` gave
`{0}`.

**No pointer arithmetic.** In C, you can add a number to an address and wander through memory, a common source of
security holes. Go refuses: we tried `p = p + 1` on a `*int` and got
`invalid operation: p + 1 (mismatched types *int and untyped int)`. A Go pointer points at a real value or at nil.

**Escape analysis.** A function's own variables normally live in a short-lived area of memory called the **stack**,
cleared when the function returns. Returning `&p` for a local `p` would be a classic bug in C. In Go it is fine: the
compiler notices that the address **escapes** the function, and keeps the value in longer-lived memory, the **heap**,
instead. You can watch it decide: `go build -gcflags=-m` on our test file printed `moved to heap: p` for exactly that
function. Heap values cost a little more, because Go's **garbage collector** (the part of the runtime that frees
memory nobody uses any more) must later clean them up. That is one reason Go code passes small structs by value.

**When not to.** Slices and maps already share their data (chapters 9 and 10), so you rarely need a pointer to them.
Small structs, like a `Parcel`, are cheap to copy, and a copy can never be changed behind your back.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain that Go passes copies, so a function cannot change your value without its address.
- Use `&` to take an address and `*` to read or write through it.
- Choose a pointer receiver for methods that change their value.
- Recognise a nil pointer panic, and guard against it.

:::photo{src="/lesson-images/go/go-11-notes.webp" alt="Handwritten notes about Go pointers: functions get a copy, ampersand takes the address, star reads or writes through it, pointer receiver to change, a nil pointer panics, check p equals nil" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 12: methods and interfaces, and how a bike and a van can both deliver.
:::
