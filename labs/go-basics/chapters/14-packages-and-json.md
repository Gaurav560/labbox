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
Every Go file belongs to a **package**: the first line says which. All the files in one folder are one package, and
they share everything: a function in one file can call a lower-case function in another file of the same folder.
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
`github.com/someone/project`, and `go get` downloads them (see Go deeper). This lab's machine has no outside modules:
everything in this course uses only the standard library.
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

Tags are fussy about their spelling, and the compiler does not check them, but `go vet` (chapter 6) does. We tried
two broken tags. `` `json:van` `` (no quotes around the name) and `` `json: "count"` `` (a space after the colon)
both made `go vet` say `struct field tag ... not compatible with reflect.StructTag.Get: bad syntax for struct tag
value`. Check runs `go vet` first, so a broken tag shows up there as "does not compile".
:::

:::step{type=concept title="JSON in, JSON out"}
Two functions do the work (`import "encoding/json"`):

```go
data, err := json.Marshal(p)        // a Go value becomes JSON bytes
err = json.Unmarshal(data, &back)   // JSON bytes fill in a Go value
```

**Marshal** means turning a value into a format you can store or send; **unmarshal** is the way back. (Other
languages say serialise and deserialise.)

- `Marshal` gives `[]byte` (chapter 8: bytes), which `string(data)` turns into text.
- `Unmarshal` needs a **pointer** (`&back`, chapter 11), because it has to change your variable. We left out the `&`:
  it compiled, `go vet` warned `call of Unmarshal passes non-pointer as second argument`, and when run, `Unmarshal`
  returned the error `json: Unmarshal(non-pointer main.M)`.
- Unknown keys, like `colour` in line two, are ignored. Missing keys leave the zero value: line two has no
  `Fragile`, so it is `false`.
- Keys are matched without caring about capitals when no exact match exists: `{"VAN":"Van 9"}` filled a field tagged
  `van` (we tried it).
- And JSON of the wrong shape, like a number where the struct wants a string, comes back as an **error**, never a
  panic: line three. Broken JSON too: `{"van": oops}` gave `invalid character 'o' looking for beginning of value`.
:::

:::step{type=example title="Worked example: saving a delivery"}
```go
type Delivery struct {
	Stop    string `json:"stop"`
	Minutes int    `json:"minutes"`
}

func SaveDelivery(stop string, minutes int) ([]byte, error) {
	return json.Marshal(Delivery{Stop: stop, Minutes: minutes})
}

// SaveDelivery("MG Road", 25) gives {"stop":"MG Road","minutes":25}
```

1. Tags choose the JSON keys, in the style the other systems expect: small letters, with an underscore between
   words, are common in JSON.
2. Build the struct value with a struct literal (chapter 10), then `json.Marshal` it.
3. `Marshal` already returns `([]byte, error)`, the same two results `SaveDelivery` promises, so its call can be
   returned directly.
:::

:::step{type=task task=save_manifest title="Your turn: save a manifest" file="14-packages-and-json/manifest.go" line="11-22"}
Open `manifest.go`. Give each field of `Manifest` a json tag, so the keys are `van`, `count` and `parcels`, then make
`SaveManifest(van, parcels)` give back the JSON of a `Manifest` for that van, with `Count` set to how many parcels there
are.

Your steps, in words:

1. After each of the three fields, add a tag in backticks, exactly like the `Parcel` struct above it does.
2. Import `encoding/json`.
3. In `SaveManifest`, build a `Manifest` with the van, `len(parcels)` as the count, and the parcels, and return
   `json.Marshal` of it, like the worked example.

```bash run
cd /workspace/14-packages-and-json && go run run.go
```

The first line should read
`{"van":"Van 7","count":1,"parcels":[{"id":"P-101","weight_kg":4,"city":"Pune"}]} <nil>`. Then press **Check**.

The usual slip: forgetting the tags. The JSON then uses the Go names, `{"Van":"Van 7","Count":...}`, and Check says
which key is missing.
:::

:::step{type=predict title="Guess first"}
:::question
A struct has a field `price int` (small p). What happens to it in `json.Marshal`?
:::
- [ ] It becomes `"price"`
- [x] It is left out
- [ ] A compile error
:::explain
Lower-case fields are not exported, so the `json` package cannot see them.
:::
:::

:::step{type=task task=load_manifest title="Your turn: load it back" file="14-packages-and-json/manifest.go" line="24-28"}
In `manifest.go`, make `LoadManifest(data)` give back the parcels in a manifest's JSON:

- broken JSON returns an error (pass on the one from `json.Unmarshal`, wrapped if you like, chapter 13);
- a manifest with no `"parcels"` key at all returns an **empty slice, not nil**, and no error.

Why "not nil"? Chapter 9 said it: a nil slice turned into JSON becomes `null`. We marshalled a manifest with a nil
list and got `"parcels":null`; with an empty slice, `"parcels":[]`. A program that sends this list on to the phone
app should send `[]`, which every app can loop over.

Your steps, in words:

1. Make a `Manifest` variable with `var m Manifest`.
2. `json.Unmarshal(data, &m)`. If it returns an error, return `nil` and that error (wrapped with `%w` if you like).
3. If `m.Parcels` is `nil` (the key was missing), return `[]Parcel{}` and `nil`.
4. Otherwise return `m.Parcels` and `nil`.

```bash run
cd /workspace/14-packages-and-json && go run run.go
```

The second line should read `[{P-202 9 Goa}] <nil>`. Then press **Check**.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is the import path of the package in folder `14-packages-and-json` of module `labbox/lab`?
:::
- [ ] `14-packages-and-json`
- [x] `labbox/lab/14-packages-and-json`
- [ ] `manifest`
:::explain
Module path plus folder. `manifest` is the package's name, which you use in code after importing it.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why does `json.Unmarshal(data, &m)` take `&m`?
:::
- [x] It has to fill in `m`, so it needs its address
- [ ] `&` makes it faster
:::explain
A function given a copy could not change your variable (chapter 11).
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `json:"city,omitempty"` do when the city is `""`?
:::
- [ ] Writes `"city":""`
- [x] Leaves the key out
:::explain
`omitempty` skips zero values: empty strings, 0, false, nil.
:::
:::

:::step{type=deep-dive title="Go deeper: go get, the standard library and json.Decoder"}
**go get.** `go get github.com/someone/project` adds a module to `go.mod`, and the file `go.sum` records a
**checksum** (a short fingerprint computed from the downloaded code) of every download. If the same version is ever
downloaded again and its fingerprint differs, Go refuses it, so nobody can swap the code underneath you.

**A huge standard library.** HTTP servers, JSON, files, encryption, testing: all built in. Many Go programs need no
outside modules at all, and fewer outside modules means fewer things to update and fewer places for a security hole.

**Pretty JSON.** `json.MarshalIndent(v, "", "  ")` adds new lines and two spaces of indent, for people to read.
Maps come out with their keys sorted: we marshalled `{"b": 2, "a": 1}` and got `a` first.

**json.Decoder.** `json.NewDecoder(resp.Body).Decode(&m)` reads JSON straight from a file or a network connection
(any `io.Reader`, chapter 12), without loading it all into memory first.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain packages (a folder) and modules (`go.mod`), and import a package by its path.
- Turn structs into JSON with `json.Marshal`, and JSON into structs with `json.Unmarshal(data, &v)`.
- Choose JSON keys with struct tags, and use `omitempty`.
- Know what JSON never sees (lower-case fields), and handle broken JSON as an error.

:::photo{src="/lesson-images/go/go-14-notes.webp" alt="Handwritten notes about Go packages and JSON: a folder is a package, go.mod makes a module, import by path, capital letters are exported, json.Marshal turns a struct into JSON, and back again needs ampersand v, struct tags pick the keys, omitempty" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 15: files and a command-line program, so Parcel can read real data from disk.
:::
