:::step{type=story title="How do Go programs talk to the rest of the world?"}
Parcel's vans need to tell the depot what they carry: a **manifest**. The depot's dashboard is written in JavaScript,
the billing system in Java, the phone app in Swift. They have nothing in common, except one thing: they all read
**JSON** (JavaScript Object Notation), the text format of the web. It looks like this:
`{"van":"Van 7","count":1}`: curly brackets around **keys** in double quotes, each followed by a colon and a
**value** (text in quotes, a number, `true` or `false`, `null`, a list in square brackets, or another `{...}`).

JSON grew out of JavaScript's way of writing objects. Douglas Crockford named it and described it in the early 2000s,
and it spread because it was so much simpler than the formats before it, like XML. Today it has its own standards
(ECMA-404 and RFC 8259), and almost every web service in the world sends and receives it.

Go speaks JSON fluently, through one package in its standard library, and a tiny feature called **struct tags** that
turns `Weight` into `weight_kg` on the way out. To get there you first need to know how Go finds code in the first
place: **packages** and **modules**, the reason every file in this course starts with `package` something.

:::mission
Write `SaveManifest`, which turns a van's manifest into JSON, and `LoadManifest`, which reads one back, refusing broken
JSON.
:::
:::

:::step{type=concept title="Packages and modules"}
Every Go file belongs to a **package**: the line that begins with `package`, near the top, says which. All the files in
one folder are one package, and they share everything: a function in one file can call a lower-case function in another
file of the same folder.
(The `//go:build ignore` files in this course are the exception from chapter 1: each is its own little program.)

A **module** is a whole project: a folder with a `go.mod` file at the top, and every package in the folders below it.
Look at yours:

```bash run
cd /workspace && head -3 go.mod && cd 14-packages-and-json && go list .
```

```text
module labbox/lab

go 1.27
labbox/lab/14-packages-and-json
```

`head -3 go.mod` printed the first three lines of the file: the module's name, `labbox/lab`, a blank line, and the
Go version the module is written for, `go 1.27`. Then `go list .` printed the import path of the package in the
current folder (`.` means "this folder").

So the package in the folder `14-packages-and-json` has the **import path** `labbox/lab/14-packages-and-json`: the
module's name, a slash, then the folder. That is exactly what `run.go` imports:

```go
import manifest "labbox/lab/14-packages-and-json"
```

The word `manifest` before the path is the name you use in this file, as in chapter 2. (The folder name starts with
a digit and has dashes, which a Go name cannot have, so the package inside is called `manifest`.)

From outside, only names that start with a **capital letter** can be used (chapter 2): `manifest.SaveManifest` works,
a lower-case `manifest.helper` would not compile. Real modules are named after where they live, like
`github.com/someone/project`, so that other people can find and use them. The programs of this course need only the
standard library. Later in this chapter you make a module of your own, and it uses one package from the internet.
:::

:::step{type=try title="A parcel becomes JSON" file="14-packages-and-json/json.go" line="11-30"}
Open `json.go`:

```go
type Parcel struct {
	ID      string `json:"id"`
	Weight  int    `json:"weight_kg"`
	City    string `json:"city,omitempty"`
	secret  string
	Fragile bool
}

func main() {
	p := Parcel{ID: "P-101", Weight: 4, secret: "only Go sees me", Fragile: true}
	data, err := json.Marshal(p)
	fmt.Println(string(data), err)

	var back Parcel
	err = json.Unmarshal([]byte(`{"id":"P-202","weight_kg":9,"city":"Goa","colour":"red"}`), &back)
	fmt.Printf("%+v %v\n", back, err)

	err = json.Unmarshal([]byte(`{"id": 42}`), &back)
	fmt.Println(err)
}
```

```bash run
cd /workspace/14-packages-and-json && go run json.go
```

```text
{"id":"P-101","weight_kg":4,"Fragile":true} <nil>
{ID:P-202 Weight:9 City:Goa secret: Fragile:false} <nil>
json: cannot unmarshal number into Go struct field Parcel.id of type string
```

Read the first line closely (it comes from lines 20 to 22):

- The text between backticks (`` ` ``) after a field is a **struct tag**: a note attached to the field that other
  code can read. `json:"weight_kg"` renames `Weight` in the JSON.
- `city,omitempty` left the city out entirely, because it was empty (line 20 never set a city).
- `secret` is missing: it starts with a small letter, so the `json` package, which lives in another package, is not
  allowed to see it.
- `Fragile` has no tag, so it keeps its Go name, capital F and all.

Lines two and three are JSON going the other way, into a Go struct; the next step explains them.

Tags are fussy about their spelling, and the compiler does not check them. We tried two broken ones,
`` `json:van` `` (no quotes around the name) and `` `json: "van"` `` (a space after the colon). Both compiled, the
program ran, and the key in the JSON was simply `Van` again, as if there were no tag. `go vet` (chapter 6) does look at
tags. It said `struct field tag ... not compatible with reflect.StructTag.Get: bad syntax for struct tag value` about both.
So when a tag seems to do nothing, ask `go vet`; Check asks it too, and tells you the line.
:::

:::step{type=concept title="JSON in, JSON out" file="14-packages-and-json/json.go" line="19-30"}
Two functions do the work (`import "encoding/json"`):

```go
data, err := json.Marshal(p)        // a Go value becomes JSON bytes
err = json.Unmarshal(data, &back)   // JSON bytes fill in a Go value
```

**Marshal** means turning a value into a format you can store or send; **unmarshal** is the way back. (Other
languages say serialise and deserialise.)

- `Marshal` gives `[]byte` (chapter 8: bytes), which `string(data)` turns into text.
- `Unmarshal` needs a **pointer** (`&back`, chapter 11), because it has to change your variable. We left out the `&` in a
  small program with a struct `M`. It compiled, but `Unmarshal` returned the error `json: Unmarshal(non-pointer main.M)`,
  and `go vet` warned `call of Unmarshal passes non-pointer as second argument`.
- Unknown keys, like `colour` in line two, are ignored. Missing keys leave the zero value: line two has no
  `Fragile`, so it is `false`.
- Keys are matched without caring about capitals when no exact match exists: `{"VAN":"Van 9"}` filled a field tagged
  `van` (we tried it).
- And JSON of the wrong shape, like a number where the struct wants a string, comes back as an **error**, never a
  panic: line three. Broken JSON too: `{"van": oops}` gave `invalid character 'o' looking for beginning of value`.
:::

:::step{type=example title="Worked example: a delivery, saved and loaded"}
Two functions for one small type, a stop and how many minutes it took (only to read, it is not in your folder):

```go
type Delivery struct {
	Stop    string `json:"stop"`
	Minutes int    `json:"minutes"`
}

func SaveDelivery(stop string, minutes int) ([]byte, error) {
	return json.Marshal(Delivery{Stop: stop, Minutes: minutes})
}

func LoadDelivery(data []byte) (Delivery, error) {
	var d Delivery
	if err := json.Unmarshal(data, &d); err != nil {
		return Delivery{}, fmt.Errorf("load delivery: %w", err)
	}
	return d, nil
}
```

| We called | and got |
|---|---|
| `SaveDelivery("MG Road", 25)` | `{"stop":"MG Road","minutes":25}` and `nil` |
| `LoadDelivery` with that JSON | `{MG Road 25}` and `nil` |
| `LoadDelivery` with `{"stop":"MG Road","minutes":"soon"}` | an empty `Delivery` and the error `load delivery: json: cannot unmarshal string into Go struct field Delivery.minutes of type int` |
| `LoadDelivery` with `{"stop":"MG Road"}` | `{MG Road 0}` and `nil` |

1. The tags choose the JSON keys, in the style the other systems expect: small letters, with an underscore between
   words, are common in JSON.
2. `SaveDelivery` builds the struct value (chapter 10) and hands it to `json.Marshal`. That already returns
   `([]byte, error)`, the same two results `SaveDelivery` promises, so its call can be returned directly.
3. `LoadDelivery` goes the other way. It makes an empty `Delivery`, lets `Unmarshal` fill it in through its address, and
   passes an error on with a few words of its own (chapter 13).
4. The last row is worth a second look: a missing key is **not** an error. The field just keeps its zero value.
:::

:::step{type=task task=save_manifest title="Your turn: save a manifest" file="14-packages-and-json/manifest.go" line="11-22"}
A manifest is the list of what a van carries. `manifest.go` has the types for it: `Parcel`, whose tags are there already,
and `Manifest`, which has none yet. `SaveManifest(van, parcels)` turns one van's manifest into JSON:

- The keys of the JSON are `van`, `count` and `parcels`, all in small letters.
- `count` says how many parcels there are. Whoever calls `SaveManifest` does not tell you that number.
- For Van 7 with one parcel, the JSON is
  `{"van":"Van 7","count":1,"parcels":[{"id":"P-101","weight_kg":4,"city":"Pune"}]}`.

So there is work in two places, in the type and in the function. What does each of them decide about the JSON?

```bash run
cd /workspace/14-packages-and-json && go run run.go
```

The first line should be the JSON from above, with `<nil>` behind it. Then press **Check**.

The usual slips, each one tried on this lab's machine:

- `{"Van":"Van 7","Count":1,...` has the names from Go, not those from the task. The tags are missing, or Go cannot read
  them.
- `more than one character in rune literal`: the tag stands in single quotes. A tag stands between backticks
  (`` ` ``). On most keyboards that key is at the top left, above Tab.
- `"count":0`: nobody has filled in `Count`. A struct does not count its own parcels.
:::

:::step{type=predict title="Guess first"}
:::question
The JSON `{"van":"Van 1"}` has no key `parcels`. We unmarshal it into `var m Manifest`. What is `m.Parcels` after that?
:::
- [ ] An empty slice with no items, `[]Parcel{}`
- [x] `nil`
- [ ] Nobody can say, because `Unmarshal` returns an error
:::explain
A missing key is no error. The field keeps its zero value, and for a slice that is `nil`. Printed, it looks just like an
empty slice. The next task shows where the difference counts.
:::
:::

:::step{type=task task=load_manifest title="Your turn: load it back" file="14-packages-and-json/manifest.go" line="24-28"}
`LoadManifest(data)`, in the same file, gets such JSON as bytes and gives back only its parcels:

- JSON with two parcels gives those two parcels and `nil`.
- Broken JSON, like `{"van": oops}`, gives an error. `json.Unmarshal` tells you about it; pass that on, with or without
  words of your own.
- A manifest with no `parcels` at all, `{"van":"Van 1"}`, is fine: no error, and an **empty slice, not nil**.

Why "not nil"? A nil slice turned into JSON becomes `null`: we marshalled a manifest with a nil list and got
`"parcels":null`. With an empty slice it was `"parcels":[]`. A program that sends this list on to the phone app should
send `[]`, which every app can loop over.

Your function returns only the parcels, but the JSON describes a whole manifest. Into which type do you unmarshal? And
after your answer to "Guess first", what is left to do before you return?

```bash run
cd /workspace/14-packages-and-json && go run run.go
```

The second line should read `[{P-202 9 Goa}] <nil>`. `run.go` does not try a manifest without parcels. Add these two lines at
the end of its `main`:

```go
parcels, err = manifest.LoadManifest([]byte(`{"van":"Van 1"}`))
fmt.Println(parcels == nil, err)
```

They should print `false <nil>`. (A plain `fmt.Println(parcels)` would not help you here: a nil slice and an empty one
look the same on the screen.) Then press **Check**.

The usual slip, tried on this lab's machine: `json: Unmarshal(non-pointer manifest.Manifest)`. `Unmarshal` got a copy of
your variable instead of its address (chapter 11).
:::

:::step{type=try title="A project of your own" file="14-packages-and-json/vanlist/main.go" line="1-17"}
So far you have worked in a module that was ready when you came. Outside this lab, every project begins with making one.
The folder `vanlist` holds a small program with **two** packages. It writes a van's list of parcels into a file, and reads
it back:

| File | Package | What it does |
|---|---|---|
| `vanlist/main.go` | `main` | the program: saves a list, then loads it again |
| `vanlist/store/store.go` | `store` | `Save` and `Load`: a list goes into a JSON file, and comes back |

`main.go` imports the other package by its path, `"example.com/vanlist/store"`. Run it:

```bash run
cd /workspace/14-packages-and-json/vanlist && go run .
```

```text
main.go:7:2: no required module provides package example.com/vanlist/store; to add it:
	go get example.com/vanlist/store
```

(`go run .` runs the package in this folder, with all its files.) Go knows no module with the name `example.com/vanlist`,
because nobody has made it yet. Do not follow the advice in the second line: `go get` looks for a module on the internet,
and yours is right here. You make it with **`go mod init`** and a name:

```bash run
cd /workspace/14-packages-and-json/vanlist && go mod init example.com/vanlist && cat go.mod && go run . && cat van7.json
```

```text
go: creating new go.mod: module example.com/vanlist
go: to add module requirements and sums:
	go mod tidy
module example.com/vanlist

go 1.27.5
3 parcels: [P-101 P-102 P-103] <nil>
[
  "P-101",
  "P-102",
  "P-103"
]
```

One small file, `go.mod`, has turned the folder into a module. (A module is made once. Run the command a second time, and Go
stops with `go.mod already exists`.) Now the path in the import fits: the module's name, a slash, the folder `store`. And
there is a new file, `van7.json`. This is how `store.go` wrote it:

```go
func Save(path string, ids []string) error {
	data, err := json.MarshalIndent(ids, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o644)
}
```

- `json.MarshalIndent` is `Marshal` for people: every item on a line of its own, moved in by two spaces.
- `os.WriteFile`, from the package `os` ("operating system"), writes bytes into a file. It makes the file when there is
  none, and it **replaces** everything in it when there is one. `0o644` says who may do what with a new file: you may read
  it and write it, everybody else may only read it.
- `Load` goes the other way, with `os.ReadFile`. Files can fail in many ways (a full disk, a wrong name), so both
  functions give back an error, and `main` looks at it.

Why two packages? `main` says what the program does, and it does not care how a list gets into a file. If the lists move
into a database one day, only `store` changes.

**A package of somebody else** comes from the internet. [pkg.go.dev](https://pkg.go.dev) is the place to look for one. Go's
own tutorial takes a very small one, `rsc.io/quote`, so we take it too. In `main.go`, write `"rsc.io/quote"` on a line of
its own under the import of `store`, and `fmt.Println(quote.Go())` as the last line of `main`. Then:

```bash run
cd /workspace/14-packages-and-json/vanlist && go mod tidy && go run .
```

```text
go: finding module for package rsc.io/quote
go: downloading rsc.io/quote v1.5.2
go: found rsc.io/quote in rsc.io/quote v1.5.2
go: downloading rsc.io/sampler v1.3.0
go: downloading golang.org/x/text v0.0.0-20170915032832-14c0d48ead0c
3 parcels: [P-101 P-102 P-103] <nil>
Don't communicate by sharing memory, share memory by communicating.
```

`go mod tidy` reads your imports and downloads what is missing. (This package uses two others, so there are three
downloads.) It also writes every version into `go.mod`: look for the line `require rsc.io/quote v1.5.2`. Whoever builds your
program next year gets exactly the same code. Your lab machine can reach the place where Go modules are kept, though nothing
else on the internet. If that place does not answer today, take the two lines out again: nothing later needs them. (What the
quote means, you will see in chapter 16.)

Now you: make a new file, `store/has.go`, that begins with `package store`. Write a function in it,
`Has(ids []string, id string) bool`, which says whether a parcel is on the list (chapter 9 has a function that helps). At
the end of `main`, print `store.Has(ids, "P-102")`. It should say `true`. Then call it `has`, with a small letter, in both
files. We got `undefined: store.has`: the other package cannot see it any more. Give it its capital letter back.

**The same on your own computer:**

1. Get Go from [go.dev/dl](https://go.dev/dl/). On Windows and on a Mac, open the file that you downloaded, and it leads you
   through. On Linux, unpack it into `/usr/local`, as the page [go.dev/doc/install](https://go.dev/doc/install) shows line by
   line. Open a new terminal. `go version` must answer.
2. `mkdir vanlist`, `cd vanlist`, `go mod init example.com/vanlist`. That is a whole project. Write your `main.go` in there.
   (If you want to publish it on GitHub, take its address there as the name: `github.com/yourname/vanlist`.)
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is the import path of the package in folder `14-packages-and-json` of module `labbox/lab`?
:::
- [x] `labbox/lab/14-packages-and-json`
- [ ] `labbox/lab/14-packages-and-json/manifest`
- [ ] `14-packages-and-json`
:::explain
The module's name, a slash, then the folder. `manifest` is the name of the package: you use it in the code after the
import, and it is not part of the path.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why does `json.Unmarshal(data, &m)` take `&m`?
:::
- [ ] A copy of `m` would work as well, but it would be slower
- [ ] It returns a new struct, and `&m` says where the old one was
- [x] It has to fill in `m`, so it needs its address
:::explain
A function that gets a copy cannot change your variable (chapter 11). `Unmarshal` returns only an error; the data goes
straight into `m`.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `json:"city,omitempty"` do when the city is `""`?
:::
- [x] It leaves the key out
- [ ] It writes `"city":""`
- [ ] It writes `"city":null`
:::explain
`omitempty` leaves out everything that is empty: `""`, `0`, `false`, `nil`, and a slice or a map with nothing in it.
:::
:::

:::step{type=deep-dive title="Go deeper: go get, the standard library and json.Decoder"}
**go get and go.sum.** `go get github.com/someone/project@v1.3.4` adds a module to `go.mod`, or changes its version; with
`@latest` you get the newest one. The file `go.sum` records a **checksum** (a short fingerprint computed from the downloaded
code) of every download. If the same version is ever downloaded again and its fingerprint differs, Go refuses it, so nobody
can swap the code underneath you.

**A huge standard library.** HTTP servers, JSON, files, encryption, testing: all built in. Many Go programs need no
outside modules at all, and fewer outside modules means fewer things to update and fewer places for a security hole.

**Maps in JSON** come out with their keys sorted: we marshalled a map with `"b": 2` and `"a": 1` and got `{"a":1,"b":2}`.

**A struct is never empty.** `omitempty` does not leave out a struct inside your struct: ours came out as
`"inner":{"id":"","weight_kg":0}`. Since Go 1.24 (2025) the tag `omitzero` does that: it leaves out a field that has its
zero value.

**json.Decoder.** `json.NewDecoder(resp.Body).Decode(&m)` reads JSON straight from a file or a network connection
(any `io.Reader`, chapter 12), without loading it all into memory first.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Start a project with `go mod init`, split it into packages (folders), and import a package by its path.
- Fetch a package of somebody else with `go mod tidy`, and find its version in `go.mod`.
- Write a whole file with `os.WriteFile`, and read one with `os.ReadFile`.
- Turn structs into JSON with `json.Marshal`, and JSON into structs with `json.Unmarshal(data, &v)`.
- Choose JSON keys with struct tags, and use `omitempty`.
- Know what JSON never sees (lower-case fields), and handle broken JSON as an error.

:::photo{src="/lesson-images/go/go-14-notes.webp" alt="Handwritten notes about Go packages and JSON: a folder is a package, go.mod makes a module, import by path, capital letters are exported, json.Marshal turns a struct into JSON, and back again needs ampersand v, struct tags pick the keys, omitempty" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 15: files and a command-line program, so Parcel can read real data from disk.
:::
