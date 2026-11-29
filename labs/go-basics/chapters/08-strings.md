:::step{type=story title="How long is the name José?"}
Count the letters: J, o, s, é. Four. Ask Go:

```text
5
```

Five. Go is not wrong; it is answering a different question. Go strings are made of **bytes**, and the é takes two of
them. A **byte** is 8 bits, a number from 0 to 255, the unit computers store everything in. It sounds like a detail until Parcel delivers to Bengaluru, Köln and São Paulo, and every address with an accent,
or in Hindi, or with an emoji, gets counted, cut and capitalised wrongly. Today you learn to handle text the way the
world writes it.

:::mission
Write `CountWords`, which counts the words in messy text, and `CleanName`, which tidies a badly typed name.
:::
:::

:::step{type=try title="Bytes and runes" file="08-strings/jose.go" line="10-16"}
Open `jose.go` and run it:

```go
word := "José"
fmt.Println(len(word), utf8.RuneCountInString(word))
fmt.Println(word[3], string(word[3]))
for i, r := range word {
	fmt.Println(i, string(r))
}
```

```bash run
cd /workspace/08-strings && go run jose.go
```

```text
5 4
195 Ã
0 J
1 o
2 s
3 é
```

Line by line:

- Line 13: `len(word)` counts **bytes**: 5. `utf8.RuneCountInString` (from the package `unicode/utf8`) counts
  characters, which Go calls **runes**: 4.
- Line 14: `word[3]` is one **byte**, `195`. On its own it is only the first half of the é: turned into a string by
  itself, it prints as `Ã`, a different character.
- Lines 15 to 17: `range` over a string is smart. It walks by **runes** (whole characters), and `i` is the byte
  position where each one starts: 0, 1, 2, 3. If there were a letter after the é, it would start at 5, because the é
  fills bytes 3 and 4.

Here is the whole word, byte by byte. We printed `[]byte("José")` to get these numbers:

| Byte position | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| Byte value | 74 | 111 | 115 | 195 | 169 |
| Character | J | o | s | é (first byte) | é (second byte) |

How does a computer know that 195 starts a two-byte character? The rules are called **UTF-8**, an **encoding**: a
way of writing every Unicode character (chapter 5) as bytes. Plain English letters take one byte each, so old English
text is already valid UTF-8. Letters like é take two bytes, Hindi letters three, and an emoji four. We measured:
`len("नमस्ते")` is 18 bytes for 6 runes, and `len("🚚")` is 4.

Ken Thompson and Rob Pike, two of Go's three designers, invented UTF-8 in September 1992, sketching it on a placemat
in a New Jersey diner. Today almost every web page in the world is written in it, and Go strings use it from the
start.
:::

:::step{type=concept title="The everyday string toolbox"}
The `strings` package (`import "strings"`) has the tools for messy text:

| Code | Gives |
|---|---|
| `strings.TrimSpace(s)` | s without spaces, tabs or new lines at the ends |
| `strings.Fields(s)` | the words of s, split on any run of spaces |
| `strings.Split(s, ",")` | the pieces between commas, empty ones included |
| `strings.ToUpper(s)`, `ToLower` | capitals or small letters, for every script |
| `strings.Contains(s, "x")` | does it appear inside? |
| `strings.Join(parts, " ")` | the pieces glued back together |

Strings never change in Go: every function gives back a **new** string. We tried to change one letter,
`s[0] = 80`, and Go refused: `cannot assign to s[0] (neither addressable nor a map index expression)`. A value that
can never change is called **immutable**. To change text, you build a new string.
:::

:::step{type=try title="Tidy an address typed in a hurry" file="08-strings/tidy.go" line="10-15"}
```bash run
cd /workspace/08-strings && go run tidy.go
```

```text
[   12 mg ROAD,  pune  ]
[12 mg ROAD,  pune]
[12 mg ROAD, pune] 4
PUNE true [a b  c]
```

The four output lines come from lines 13 to 16 of `tidy.go`:

1. `fmt.Printf("[%s]\n", typed)` prints the typed text between square brackets, so the spaces at its ends are
   visible.
2. `TrimSpace` cleaned the ends, and kept the two spaces in the middle.
3. `Fields` found the 4 words however many spaces sat between them. `Println` shows a slice of strings in square
   brackets with one space between items, so `[12 mg ROAD, pune]` is four strings: `12`, `mg`, `ROAD,` and `pune`.
   (The comma stays stuck to `ROAD,`: Fields splits only on spaces, tabs and new lines.)
4. `ToUpper` gave `PUNE`; `Contains` found `ROAD`, so `true`; and `Split("a,b,,c", ",")` gave four pieces, one of them
   **empty**, because Split cuts at every single comma. The empty piece is the reason for the double space in
   `[a b  c]`.

`Fields` is usually what you want for words. We checked the difference on spaces too: `strings.Split("  a b", " ")`
gave four pieces, `"" "" "a" "b"`, two of them empty, while `strings.Fields` gave just `"a" "b"`.
:::

:::step{type=task task=count_words title="Your turn: count the words" file="08-strings/words.go" line="9-12"}
Open `words.go` and make `CountWords(text)` count the words separated by spaces, tabs or new lines.

`CountWords("Go is fun")` gives `3`, `CountWords("  lots   of   spaces  ")` gives `3`, and `CountWords("")` gives `0`.

Your steps, in words: import `strings`, split the text into words with the toolbox function that ignores runs of
spaces, and return how many pieces you got (`len` of the slice). One line is enough.

```bash run
cd /workspace/08-strings && go run run.go
```

The first line should read `3 3`. Then press **Check**; it also tries `"hello, world"` (2) and a text with a tab and a
new line in it.

The usual slip, tried on this lab's machine: splitting with `strings.Split(text, " ")`. The extra spaces become empty
pieces, so `"  lots   of   spaces  "` gives far too many, and even the empty text `""` gives `1` (one empty piece),
where `Fields` gives `0`.
:::

:::step{type=example title="Worked example: capital first, by runes"}
```go
func Capitalise(word string) string {
	runes := []rune(strings.ToLower(word))
	if len(runes) == 0 {
		return ""
	}
	runes[0] = unicode.ToUpper(runes[0])
	return string(runes)
}

Capitalise("éLAN")   // "Élan"
```

1. `strings.ToLower` makes the whole word small first: `"élan"`.
2. `[]rune(...)` turns the string into a slice of whole characters, so position 0 is the whole é, not half of it.
3. The empty check comes before `runes[0]`: asking for position 0 of an empty slice panics (chapter 6).
4. `unicode.ToUpper` makes one rune a capital (`import "unicode"`), and `runes[0] = ...` puts it back in place. A
   slice can be changed, unlike a string.
5. `string(runes)` turns it back into a string.

We ran it: `"Élan"`. Then we tried the byte way, `strings.ToUpper(w[:1]) + strings.ToLower(w[1:])`, on `"éLAN rao"`.
It gave `"��lan Rao"`: `w[:1]` is the first byte only, half of the é, and the two halves came out as two broken
characters (`�` is what a program shows for bytes that are not a whole character). The `Rao` was fine, because R is
one byte. Runes keep the world's letters whole.
:::

:::step{type=predict title="Guess first"}
:::question
What is `len("naïve")`?
:::
- [ ] `5`
- [x] `6`
- [ ] `4`
:::explain
`len` counts bytes, and ï takes two. There are 5 characters but 6 bytes.
:::
:::

:::step{type=task task=clean_name title="Your turn: a tidy name" file="08-strings/words.go" line="4-7"}
In `words.go`, make `CleanName(raw)` return the name with no spaces at either end, one space between words, and each word
starting with a capital letter followed by small letters.

`CleanName("  riya   SHARMA ")` gives `"Riya Sharma"`, `CleanName("ARJUN")` gives `"Arjun"`, `CleanName("   ")`
gives `""`, and `CleanName("éLAN rao")` gives `"Élan Rao"`.

Your steps, in words:

1. Split the name into words with `strings.Fields`: that already drops the spaces at the ends and in between.
2. Loop over the words with `for i, w := range parts`, and capitalise each one the way the worked example does, by
   runes. Store it back with `parts[i] = ...`.
3. Glue the words back together with `strings.Join` and one space.

A word from `Fields` is never empty, so here you do not need the empty check; an all-space name gives no words, and
`Join` of no words is `""`.

```bash run
cd /workspace/08-strings && go run run.go
```

The second line should read `[Riya Sharma]` (the square brackets are only there to show the ends). Then press
**Check**.

The usual slip, tried on this lab's machine: capitalising by bytes, `w[:1]`. It works for every English name, and
gives `"��lan Rao"` for `"éLAN rao"`; Check names that case and says what happened.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which counts the characters of a string, not its bytes?
:::
- [ ] `len(s)`
- [x] `utf8.RuneCountInString(s)`
:::explain
`len` is bytes. Runes are whole characters.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
What does `strings.Fields("  a  b ")` give?
:::
- [x] `[a b]`
- [ ] `[ a  b ]`
- [ ] `[a  b]`
:::explain
`Fields` splits on any run of white space and drops the empty pieces.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `range` over a string give you?
:::
- [ ] Each byte
- [x] Each rune (whole character), with the byte position where it starts
:::explain
That is why the positions jumped in `jose.go`: the é starts at byte 3 and takes two bytes.
:::
:::

:::step{type=deep-dive title="Go deeper: strings.Builder, byte slices and normalisation"}
**strings.Builder.** Because strings never change, joining with `+` makes a whole new string each time, copying
everything so far. In a loop over thousands of pieces that is a lot of copying. A **builder** collects the pieces and
makes one string at the end: `var b strings.Builder; b.WriteString("go "); b.WriteString("fast"); s := b.String()`
gave `go fast`.

**[]byte.** Files and networks deliver bytes. `[]byte(s)` and `string(b)` convert, and the `bytes` package mirrors
`strings` for byte slices. Chapter 15 reads a file this way.

**Normalisation.** "é" can be one rune or two: an e followed by a separate accent mark (written `"e\u0301"` in Go).
They look the same on screen, but Go compares bytes: we tried `"e\u0301" == "é"`, and it was `false` (the two-rune
form is 3 bytes). The package `golang.org/x/text/unicode/norm`, an extra module from the Go team (not in the
standard library), turns both into the same form before you compare.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain bytes versus runes: `len("José")` is 5, but it has 4 characters.
- Walk text by characters with `range`, and convert to `[]rune` to cut or capitalise safely.
- Tidy text with `TrimSpace`, `Fields`, `ToUpper`, `ToLower` and `Join`.
- Tell `Fields` (words) from `Split` (every separator, empty pieces included).
- Explain why strings never change, and build new ones instead.

:::photo{src="/lesson-images/go/go-08-notes.webp" alt="Handwritten notes about Go strings: len counts bytes, Jose with an accent has 5 bytes and 4 letters, range walks by rune, Fields for words, rune slice to cut safely" ai="true"}
One page of notes for this chapter.
:::

Next, chapter 9: more slices, and the secret two slices can share.
:::
