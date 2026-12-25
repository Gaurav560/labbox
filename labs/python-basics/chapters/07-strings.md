:::step{type=story title="Why does a shop's computer think samosa and SAMOSA are different?"}
Search for "samosa" in some shop apps and nothing comes up, because the menu says "SAMOSA". Type your name with a
space at the end into a form, and suddenly the site says it does not know you. Have you ever wondered why
computers are so fussy about text?

To a computer, text is a row of characters, and `s` and `S` are simply different characters. A space is a
character too. So the same word can hide in a hundred messy shapes, and programs that work with real people's
typing spend a surprising amount of effort **cleaning text up**.

Pocket reads lines from receipts and names that people typed. Today you teach it to tidy them.

:::mission
Write `count_words`, which counts the words in any messy text, and `clean_name`, which turns a badly typed name
into a tidy one.
:::
:::

:::step{type=concept title="A string is a row of characters"}
You have used strings since chapter 1. Now look inside one. A string is a **sequence**: characters in a fixed
order, each with a position number, its **index**. As with lists in chapter 5, positions start at **0**. And
Python lets you count from the end too, with negative numbers:

| Character | `S` | `a` | `m` | `o` | `s` | `a` |
|---|---|---|---|---|---|---|
| Index from the start | 0 | 1 | 2 | 3 | 4 | 5 |
| Index from the end | -6 | -5 | -4 | -3 | -2 | -1 |

```python
word = "Samosa"
len(word)      # 6: six characters
word[0]        # "S": the first
word[-1]       # "a": the last
word[0:3]      # "Sam": a slice, from 0 up to (not including) 3
word[2:]       # "mosa": from 2 to the end
word[::-1]     # "asomaS": the whole string, backwards
```

A **slice** `[start:stop]` gives a new string from `start` up to, but not including, `stop`, just like
`range`. Leave out a side and it goes to the edge. A third number, after a second colon, is the **step**:
`word[::2]` takes every second character (`"Sms"`), and in the last line above, `-1` walks from the end to the
beginning.

:::picture{name="beads-on-string"}
A string is beads on a thread: each bead a character, each with its place in the row.
:::

:::

:::step{type=predict title="Guess first"}
:::question
`word = "Samosa"` has 6 characters. What happens with `word[6]`?
:::
- [x] An `IndexError`
- [ ] It gives `"a"`, the last character
- [ ] It gives an empty string `""`
:::explain
Six characters have the positions 0 to 5. Position 6 does not exist, so Python stops with
`IndexError: string index out of range`. To get the last character, use `word[-1]` or `word[len(word) - 1]`.
:::
:::

:::step{type=try title="Tidy a receipt line, one method at a time" file="07-strings/receipt.py" line="2-9"}
Strings come with built-in tools called **methods**: functions that belong to a value and work on it. You call
a method with a dot after the value: `line.strip()` means "strip, applied to `line`". Open `receipt.py`:

```python
line = "   PANEER roll x2   "

print(repr(line))
print(repr(line.strip()))
print(line.strip().lower())
print(line.strip().title())
print(line.split())
print(len(line), len(line.strip()))
```

`line.strip().lower()` has two dots. Python works from left to right: it strips the line first, and then it makes all
the letters small. Now run the file:

```bash run
cd /workspace/07-strings && python3 receipt.py
```

```text
'   PANEER roll x2   '
'PANEER roll x2'
paneer roll x2
Paneer Roll X2
['PANEER', 'roll', 'x2']
20 14
```

`repr(...)` shows a string *with* its quotes, so you can see the invisible spaces. Then, line by line:

| Method | Does | Result |
|---|---|---|
| `.strip()` | removes spaces at both ends | `'PANEER roll x2'` |
| `.lower()` | all small letters | `paneer roll x2` |
| `.title()` | a capital at the start of each word, small letters after it | `Paneer Roll X2` |
| `.split()` | cuts into a list of words | `['PANEER', 'roll', 'x2']` |

Two more you will use, not in the file: `.upper()` makes all capital letters (`"paneer roll".upper()` is
`'PANEER ROLL'`), and `.replace(old, new)` swaps every `old` piece for `new` (`"paneer roll x2".replace("x2",
"(2)")` is `'paneer roll (2)'`).

And `len` says the line was 20 characters, and only 14 without the spaces around it. Six invisible spaces:
exactly the kind of thing that makes a computer say "user not found".
:::

:::step{type=concept title="Strings never change: methods make new ones"}
Try to change one letter of a string:

```python
text = "book"
text[0] = "B"
```

```text
TypeError: 'str' object does not support item assignment
```

Strings are **immutable**: once made, they never change. That is why every method *gives back a new string*
and leaves the old one alone. If you want to keep the result, store it:

```python
name = "  asha "
name.strip()          # gives back "asha", but name is still "  asha "
name = name.strip()   # now name is "asha"
```

Because each method gives back a string, you can **chain** them, left to right:

```python
"  PANEER roll  ".strip().lower()    # "paneer roll"
```

Python works it out step by step: first `.strip()`, then `.lower()` on that result.
:::

:::step{type=example title="Worked example: split with and without an argument"}
`split` is the most useful string method of all, and it has a secret. Look at the difference:

```bash run
python3 -c "print('  lots   of   spaces  '.split(' ')); print('  lots   of   spaces  '.split())"
```

```text
['', '', 'lots', '', '', 'of', '', '', 'spaces', '', '']
['lots', 'of', 'spaces']
```

1. `split(" ")` cuts at **every single space**. Two spaces in a row leave an empty string `''` between them,
   so you get eleven pieces, most of them empty.
2. `split()` with **no argument** is smarter: it treats any run of spaces, tabs or new lines as one gap, and
   ignores them at both ends. Three real words, three pieces.

When the text comes from people, `split()` with no argument is almost always what you want. You can split at
anything else, too: `"rice,mint,,bread".split(",")` gives `['rice', 'mint', '', 'bread']`.
:::

:::step{type=task task=count_words title="Your turn: count the words"}
Open `text_tools.py` and make `count_words(text)` give back how many words the text has. Words are separated
by spaces, sometimes several in a row, and sometimes tabs or new lines.

`count_words("Python is fun")` gives `3`, `count_words("  lots   of   spaces  ")` gives `3`, and an empty
string gives `0`.

```bash run
cd /workspace/07-strings && python3 -c "from text_tools import count_words; print(count_words('  lots   of   spaces  '))"
```

Then press **Check**. It also tries tabs and new lines (`"one\ttwo\nthree"` is 3 words; `\t` and `\n` are how
Python writes a tab and a new line inside a string), and a text in which the same word comes twice. It counts twice.

The usual slip: `split(" ")` instead of `split()`. With the spaces above it counts 11 pieces, empty ones
included, and the check says it counted too many.
:::

:::step{type=concept title="split and join: taking text apart and putting it back"}
`split` turns a string into a list of pieces. Its partner, `join`, does the opposite: it glues a list of
strings together, with a string of your choice in between. Notice who does the joining: the **glue** comes
first.

```python
" ".join(["Riya", "Sharma"])        # "Riya Sharma"
"-".join(["2026", "11", "22"])      # "2026-11-22"
", ".join(["rice", "mint"])         # "rice, mint"
```

So a classic way to fix messy spacing is to take the text apart with `split()` (which throws the extra spaces
away), then put it back with `" ".join(...)`, one space between each word.

A few more tools you will reach for:

- `"Roll" in "Paneer Roll"` is `True`: `in` asks whether one string appears inside another. It is
  case-sensitive, so `"roll" in "Paneer Roll"` is `False`. Compare lowered text when case should not matter:
  `"roll" == "Roll".lower()` is `True`.
- `"receipt.txt".endswith(".txt")` is `True`: `.endswith(...)` looks only at the end of a string, and
  `.startswith(...)` only at its beginning. `.count(...)` says how often a piece appears: `"Paneer Roll".count("l")` is
  `2`.
- f-strings can line text up in columns: `f"{'rice':<8}|{15:>5}|"` gives `rice    |   15|`. `<8` makes the piece 8
  characters wide with the text at the left and the spaces after it. `>5` makes it 5 wide with the text at the right
  and the spaces before it. Receipts love this: names on the left, prices on the right.
:::

:::step{type=task task=clean_name title="Your turn: a tidy name"}
People type names in every possible way. In `text_tools.py`, make `clean_name(raw)` give back the name tidied
up: no spaces at the ends, exactly one space between words, and each word starting with a capital.

`clean_name("  riya   SHARMA ")` gives `"Riya Sharma"`, `clean_name("ARJUN")` gives `"Arjun"`, and a name
that is only spaces gives `""`.

A name that was copied from a table can have a tab in it (`\t`, as in the first task). That is a gap between two words
like any other, and it becomes one space: `clean_name("meera\tnair")` gives `"Meera Nair"`.

Think of it as three moves: take the words apart, glue them back with single spaces, then fix the capitals.
Each move is a method you have met, and you can chain them on one line.

```bash run
cd /workspace/07-strings && python3 -c "from text_tools import clean_name; print(repr(clean_name('  riya   SHARMA ')))"
```

Then press **Check**.

The usual slips (we tried them): `.title()` alone fixes the capitals but keeps the spaces, `'  Riya   Sharma '`;
`.strip().title()` still keeps the three spaces in the middle, `'Riya   Sharma'` (the check spots the double
space); and `.capitalize()` only capitalises the very first letter of the whole string: `'Riya sharma'`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What is `"Pocket"[1:4]`?
:::
- [ ] `"Poc"`
- [x] `"ock"`
- [ ] `"ocke"`
:::explain
The slice starts at index 1 (`o`) and stops before index 4, so it takes positions 1, 2 and 3: `ock`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
After `name = "  Asha  "` and then `name.strip()`, what is in `name`?
:::
- [ ] `"Asha"`
- [x] `"  Asha  "`
- [ ] An error
:::explain
Strings never change. `strip()` gave back a new string, but nobody stored it, so `name` is untouched. Write
`name = name.strip()` to keep the result.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `"-".join(["a", "b", "c"])` give?
:::
- [ ] `"-a-b-c-"`
- [ ] `["a-", "b-", "c"]`
- [x] `"a-b-c"`
:::explain
`join` puts the glue only *between* the pieces, never at the ends.
:::
:::

:::step{type=deep-dive title="Go deeper: characters from every language"}
Python strings are **Unicode**: they hold characters from almost every writing system in the world, not just English
letters. Even very old ones. The **Rosetta Stone** carries one decree in three scripts (Egyptian hieroglyphs, Demotic
and Greek), and that is how hieroglyphs were finally read. Unicode has more than a thousand hieroglyphs and all the
Greek letters, so one Python string can hold both.

:::photo{src="/lesson-images/python/rosetta-stone.webp" alt="The Rosetta Stone, a dark grey stone slab covered in three bands of carved writing, in the British Museum" credit="Hans Hillewaert" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File:Rosetta_Stone.JPG"}
The Rosetta Stone, British Museum: one decree from 196 BC, carved in three scripts. Because the Greek could be read, scholars could work out the hieroglyphs. Different scripts holding the same meaning is exactly the problem Unicode solves for computers.
:::

Try it with a Hindi word:

```bash run
python3 -c "print(len('दाल'), 'दाल'[0])"
```

```text
3 द
```

The Hindi word for lentils, दाल (dal), is 3 characters to Python: द, the vowel sign ा, and ल. On screen the vowel sign
joins its letter, so it *looks* like two letters, but Python counts what is stored. Emojis, Tamil, Chinese,
Arabic: they are all just characters to Python.

On disk and on the network, text has to become **bytes** (the small numbers, 0 to 255, that computers store),
and the usual way is **UTF-8**, which uses one byte for English letters and two to four for others.
`len("rice".encode("utf-8"))` is `4`, but `len("दाल".encode("utf-8"))` is `9`: three characters, three bytes each. You will see `encoding="utf-8"` when you open files in chapter 15:
that is the reason.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Reach any character by its index (from 0, or from the end with -1) and cut slices like `text[0:3]`.
- Tidy text with `strip`, `lower`, `upper`, `title` and `replace`, remembering methods give back *new* strings.
- Take text apart with `split()` and put it together with `"glue".join(...)`.
- Ask `in` questions, compare text without caring about capitals, and line up columns with f-strings.

:::photo{src="/lesson-images/python/py-07-sketch.webp" alt="Sketchnote: Strings. A string is a row of characters, each with an index from 0; strings never change, methods give back new ones. Flow: messy riya SHARMA, split() into words, riya and SHARMA, join with one space, title() gives Riya Sharma. Remember: word[0] is the first character, word[-1] the last; split() with no argument ignores extra spaces; name.strip() alone changes nothing, store it; roll in Paneer Roll is False because capitals matter." ai="true"}
One page of notes for this chapter.
:::

**More small problems, if you like**, about ten minutes each: [Hide the card number](/labs/challenges?chapter=d11-mask-card), [From snake to camel](/labs/challenges?chapter=d14-camel), [A real PIN code?](/labs/challenges?chapter=d07-pin-code) and [Squeeze a telemetry line](/labs/challenges?chapter=d01-run-length). They come from LabBox's Challenges. The text says what must come out, Check tells you whether it does, and the way is all yours. (Opening one starts
its clock, for the board of the fastest. There is no hurry: Check does not look at the time.)

Next, chapter 8: lists, Pocket's favourite way to keep many things in one place.
:::
