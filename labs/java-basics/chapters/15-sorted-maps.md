:::step{type=story title="Which books should Shelf buy a second copy of?"}
At the end of every week the librarian asks Shelf two questions: how many times was each book borrowed, listed A to
Z so it is easy to read? And which books were borrowed most, so the library can buy a second copy?

You can count with a `HashMap` already (chapter 11). But print a `HashMap` and the titles come out in an order nobody
chose. And to rank books by their count, you need to sort a **map**, which has no `sort` method at all.

Today you meet the map that keeps its keys sorted, a one-line way to count, and the way to rank a map's entries.

:::mission
Write `loansPerTitle`, which counts a week of loans with titles A to Z, and `mostBorrowed`, which ranks the titles by
their loans.
:::
:::

:::step{type=try title="Two maps, two orders" file="15-sorted-maps/Catalog.java" line="10-20"}
Open `Catalog.java`. Lines 13 to 18 put the same six titles into two maps: a `HashMap` and a `TreeMap`. Each title
maps to its length. Run it:

```bash run
cd /workspace/15-sorted-maps && java Catalog.java
```

```text
{Beloved=7, Dune=4, Matilda=7, It=2, Ulysses=7, Emma=4}
{Beloved=7, Dune=4, Emma=4, It=2, Matilda=7, Ulysses=7}
[Austen, Dahl, Joyce, Morrison]
{Dune=2, Emma=1}
```

Look at the first two lines. The titles went in as Ulysses, Dune, Matilda, Emma, It, Beloved. The `HashMap` printed
them in an order that is neither the order they went in nor A to Z. The `TreeMap` printed them A to Z.

The last two lines are the rest of this chapter: a sorted set, and counting in one line.
:::

:::step{type=concept title="TreeMap and TreeSet: kept in order, always"}
Why does a `HashMap` scramble the order? A `HashMap` turns each key into a number, its **hash code**, and uses that
number to choose where to store the entry. That makes finding a key very fast, but the entries end up in the order
of their hash codes. That order means nothing to a person, and it can change as the map grows.

A **`TreeMap`** stores its keys in a different structure, a **red-black tree**. Picture every key as a fork in a road:
smaller keys lie to the left of it, larger ones to the right. To find a key, Java starts at the top and turns left or right
at each fork. The tree also keeps itself **balanced**: no way down gets much longer than the others, so there are never many
forks to pass. (Leonidas Guibas and Robert Sedgewick described red-black trees in 1978.) Every `put` walks down the tree and
files the new key in its right place, so the keys are **always** in order. Strings are ordered A to Z, numbers small to big.

A library's card catalog worked the same way, long before computers: every new card was filed in its place in the
drawer, so the drawer was always in order and anyone could find a title by flicking through.

:::photo{src="/lesson-images/java/card-catalog.webp" alt="A long open drawer of a card catalog on a wooden table, packed with hundreds of index cards standing upright" credit="Michael Holley" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Copyright_Card_Catalog_Drawer.jpg"}
A drawer of the copyright card catalog at the Library of Congress. Each new card was filed in its place, so the drawer never needed sorting: that is what a TreeMap does with every put.
:::

**`TreeSet`** is the same idea for a set: one of each, always sorted. Line 22 of `Catalog.java` gives it Morrison,
Austen, Joyce, Austen and Dahl, and it printed `[Austen, Dahl, Joyce, Morrison]`: the second Austen was dropped, and
the rest are A to Z.

One surprise with strings: for Java, every capital letter comes before every small one. So a `TreeSet` of Zorba, anna and
Emma prints `[Emma, Zorba, anna]`. When capitals should not matter, say so as you make it:
`new TreeMap<>(String.CASE_INSENSITIVE_ORDER)` gives anna, Emma, Zorba. (Shelf's titles all begin with a capital, so you
do not need that today.)

Check yourself: you put 30, 10 and 20 into a `TreeSet<Integer>`. It prints `[10, 20, 30]`.
:::

:::step{type=concept title="HashMap or TreeMap?"}
You now know two maps (and two sets). Which one should you use?

| | `HashMap` / `HashSet` | `TreeMap` / `TreeSet` |
|---|---|---|
| Order | none you can rely on | keys sorted |
| Finding a key | about the same time however big the map is | a little slower as it grows (it walks down the tree) |
| Use it when | you only look things up | you want the keys in order, or the smallest or largest |

Most code uses `HashMap`. Reach for `TreeMap` when order matters, like a report a person will read.

Both came with the **Java Collections Framework** in Java 1.2, at the end of 1998: `List`, `Set`, `Map` and their
classes, designed mostly by Joshua Bloch at Sun Microsystems. He later wrote *Effective Java*, one of the best-known
books about writing Java well.

:::photo{src="/lesson-images/java/joshua-bloch.webp" alt="Joshua Bloch, smiling, with glasses and short grey hair" credit="Billy Bob Bain" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File:Joshua_Bloch_at_JavaOne_2005_(cropped).jpg"}
Joshua Bloch at the JavaOne conference in 2005. The ArrayList, HashMap and TreeMap you use every day are his framework's classes.
:::

Check yourself: a report of members A to Z needs a `TreeMap`; a lookup from a member's card number to their name
needs only a `HashMap`.
:::

:::step{type=concept title="merge: count in one line" file="15-sorted-maps/Catalog.java" line="25-29"}
In chapter 11 you counted words with `getOrDefault`:

```java
counts.put(word, counts.getOrDefault(word, 0) + 1);
```

It works, but you say the key twice and the map twice. Java 8 (2014) added a method that does the whole job,
**`merge`**. Lines 25 to 29 of `Catalog.java`:

```java
Map<String, Integer> counts = new TreeMap<>();
for (String t : List.of("Dune", "Emma", "Dune")) {
    counts.merge(t, 1, Integer::sum);
}
```

`counts.merge(key, value, function)` means:

- if `key` is **not** in the map, put `value` (here 1);
- if it **is**, call `function` with the old value and `value`, and store what it gives back.

`Integer::sum` is a method reference (chapter 14) to `Integer.sum(a, b)`, which gives back `a + b`. So a new title
starts at 1, and every later loan adds 1. Press Play to watch three loans go in:

:::diagram{name="merge-steps"}
The same call handles a new key and an old one.
:::

The output line was `{Dune=2, Emma=1}`.

**Careful: why not `get` plus one?** It is the first thing many people try:

```java
counts.put(title, counts.get(title) + 1);
```

The first time a title shows up, `counts.get(title)` gives `null`, and Java cannot add 1 to `null`:

```text
java.lang.NullPointerException: Cannot invoke "java.lang.Integer.intValue()" because the return value of "java.util.Map.get(Object)" is null
```

The message says it exactly: to add, Java must turn the `Integer` object into a plain `int` with `intValue()`, and
there is no object to ask. `merge` never has this problem.

Counting by hand works the same way: one mark per visitor, added to the group already there.

:::photo{src="/lesson-images/java/tally-marks.webp" alt="A page of squared paper covered in groups of five tally marks, in rows labelled 16, 17 and 18" credit="Gunnar Creutz" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Tally_marks_counting_visitors.jpg"}
Visitors counted by hand, one tally mark each, in rows for 16, 17 and 18. Each mark is merge(row, 1, Integer::sum) done with a pen.
:::
:::

:::step{type=example title="Worked example: genres, counted A to Z"}
Readers pick their favourite genre. How many picked each one, listed A to Z? This is the shape of your first task.
(Only to read; it is not in your project.)

```java
List<String> picks = List.of("poetry", "drama", "fiction", "drama", "poetry", "comics");
Map<String, Integer> counts = new TreeMap<>();
for (String g : picks) {
    counts.merge(g, 1, Integer::sum);
}
System.out.println(counts);
```

It prints:

```text
{comics=1, drama=2, fiction=1, poetry=2}
```

1. `new TreeMap<>()` makes an empty map that keeps its keys A to Z. The variable's type is `Map`, the interface
   (chapter 10): the code that uses it only needs to know it is a map.
2. The loop visits each pick once.
3. `merge` puts 1 for a genre seen for the first time, and adds 1 to a genre seen before.
4. Printing a `TreeMap` walks its keys in order: comics, drama, fiction, poetry.
:::

:::step{type=predict title="Guess first"}
:::question
`Map<String, Integer> m = new TreeMap<>();` then `m.merge("drama", 1, Integer::sum)` twice. What does the second call
give back, and what is in `m`?
:::
- [ ] `1`, and `{drama=1}`
- [x] `2`, and `{drama=2}`
- [ ] It throws, because drama is already there
:::explain
`merge` gives back the value it stored. The first call stored 1; the second found 1 and stored `Integer.sum(1, 1)`,
which is 2.
:::
:::

:::step{type=task task=loans_per_title title="Your turn: loans per title, A to Z"}
Open `LoanStats.java`. `LOANS` on lines 8 and 9 is one week of loans at Shelf: one title per loan. (`static final` and a
name in capital letters: that is how Java writes a **constant**, one value for the whole class that nobody replaces.)

Make `loansPerTitle(loans)` give back a map from each title to how many times it was borrowed, with the titles in
alphabetical order.

Step by step:

1. Make an empty map that keeps its keys sorted.
2. Loop over the loans, and `merge` 1 into the map for each title.
3. Return the map.

```bash run
cd /workspace/15-sorted-maps && java LoanStats.java
```

The first line prints `{}` until you write it, then:

```text
{Dune=3, Emma=1, It=2, Matilda=2, Ulysses=1}
```

Press **Check**. It also checks the order of the titles, an empty list, and that the list you were given did not
change.

The usual slips: a `HashMap` gives the right counts in the order
`[Dune, Matilda, It, Ulysses, Emma]`, which the check refuses; and `counts.get(title) + 1` throws the
`NullPointerException` above.
:::

:::step{type=concept title="Ranking a map: sort its entries"}
Now the second question: which titles were borrowed most? A map has no `sort` method. Its keys are ordered (in a
`TreeMap`) or not ordered at all (in a `HashMap`), but never by their **values**. So you sort something else: its
**entries**.

An entry is one key and its value, a `Map.Entry<String, Integer>`, with `getKey()` and `getValue()`.
`counts.entrySet()` gives all of them, and in the genre example it printed:

```text
[comics=1, drama=2, fiction=1, poetry=2]
```

A set of entries can become a stream (chapter 14), and a stream can be sorted. The teacher who counted the genres wants to know
which ones hardly anybody picks. Here are the two with the fewest picks, the fewest first, ties A to Z. (Only to read; it is not
in your project.)

```java
List<String> rare = counts.entrySet().stream()
        .sorted(Map.Entry.<String, Integer>comparingByValue()
                .thenComparing(Map.Entry.comparingByKey()))
        .limit(2)
        .map(Map.Entry::getKey)
        .toList();
```

It printed `[comics, fiction]`. One line at a time:

1. `Map.Entry.comparingByValue()` is a ready-made comparator that compares two entries by their values, smallest
   first.
2. `.thenComparing(Map.Entry.comparingByKey())` is the tie rule, as in chapter 14: entries with the same value are
   compared by their keys, A to Z. Comics and fiction both have 1, so comics comes first.
3. `.limit(2)` lets only the first two entries through. The rest never reach `toList`.
4. `.map(Map.Entry::getKey)` turns each entry into its key, the genre name.

**The odd part: `<String, Integer>` after the dot.** Leave it out and Java refuses to compile. In your next task the
error would start like this (the number is the line of `.thenComparing` in your file):

```text
LoanStats.java:24: error: no suitable method found for thenComparing(Comparator<Entry<K#1,Object>>)
                        .thenComparing(Map.Entry.comparingByKey()))
                        ^
```

Java usually works out types from where a value is used. But here `comparingByValue()` is called first, and only
later passed to `sorted`, so at that moment Java cannot tell what the keys and values are, and it guesses `Object`.
Writing `Map.Entry.<String, Integer>comparingByValue()` tells it the types up front. This is called a **type
witness**: rarely needed, and this is the place you meet it most.

**And if you want the other end?** `reversed()` turns an order round (chapter 14). It turns round **everything that stands before
it**, and nothing that comes after it. At the very end of the comparator above, it flips both rules: we tried it on all four genres, and
it gave `[poetry, drama, fiction, comics]`, the ties from Z to A.

Check yourself: with counts `{a=1, b=3, c=3}`, the ranking above gives `[a, b]`.
:::

:::step{type=task task=most_borrowed title="Your turn: the most borrowed titles"}
In `LoanStats.java`, make `mostBorrowed(loans, n)` answer the question that every library loves: which books are borrowed most? It
gives back the names of the `n` titles with the most loans, the most borrowed one first.

| The loans | The answer |
|---|---|
| `LOANS`, and `n` is 3. Dune has 3 loans, It and Matilda 2 each, Emma and Ulysses 1 each | `[Dune, It, Matilda]` |
| two titles have the same number of loans | the one that comes first in the alphabet stands first |
| `n` is 10, and there are only five titles | all five |
| nobody has borrowed anything | `[]` |

This time you choose the way. The last step ranks a map, too, but it answers another question than yours.

```bash run
cd /workspace/15-sorted-maps && java LoanStats.java
```

The second line prints `[Dune, It, Matilda]` when it works. Look closely at It and Matilda: they have the same number of loans. Then
press **Check**. It brings lists of loans of its own.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You need a map you can print for the librarian, keys in alphabetical order. Which class?
:::
- [ ] `LinkedHashMap`
- [ ] `HashMap`
- [x] `TreeMap`
:::explain
A `TreeMap` keeps its keys sorted at all times. A `HashMap` stores keys by their hash codes, an order that means
nothing to a person. A `LinkedHashMap` (chapter 11) keeps the order in which you put them in.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `counts.merge("Emma", 1, Integer::sum)` do when Emma is not in `counts` yet?
:::
- [x] Puts `Emma=1`
- [ ] Throws a `NullPointerException`
- [ ] Nothing, because there is nothing to add to
:::explain
For a new key, `merge` just puts the value. It calls `Integer::sum` only when there is an old value to add to.
:::
:::

:::step{type=deep-dive title="Go deeper: what else a TreeMap knows, and counting in one stream"}
**A sorted map can answer questions about order.** Declare it as a `TreeMap` (not just a `Map`) and it has methods a
`HashMap` cannot offer. With the week's counts `{Dune=3, Emma=1, It=2, Matilda=2, Ulysses=1}`:

```java
counts.firstKey()        // Dune: the first title A to Z
counts.headMap("It")     // {Dune=3, Emma=1}: every title before It
```

There are also `lastKey()`, `tailMap(...)`, `floorKey(...)` (the largest key at or below a value) and
`ceilingKey(...)`. Real code uses them for "the next appointment after 10:00" or "every price band below 500".

**Counting with one stream.** The `Collectors` class can count for you:

```java
Map<String, Long> byGenre = picks.stream()
        .collect(Collectors.groupingBy(g -> g, TreeMap::new, Collectors.counting()));
```

It printed `{comics=1, drama=2, fiction=1, poetry=2}`. `groupingBy` groups the picks by the key the lambda gives back,
`TreeMap::new` says which kind of map to build, and `counting()` counts each group (as a `long`, so the values are
`Long`). The loop with `merge` is easier to read while you are learning; this is what you will see in many codebases.

**Sorting is stable.** Java's sort keeps items that compare equal in the order they arrived. So when the counts come
from a `TreeMap` (titles already A to Z), sorting by the count alone happens to keep ties A to Z. Do not rely on it:
counts from a `HashMap` arrive in hash order, and the ties come out scrambled. A rule you need belongs in the
comparator.

**Speed.** A `HashMap` finds a key in about the same time whether it holds ten keys or ten million. A `TreeMap` walks
down its tree, and because the tree stays balanced, that is a few dozen steps at most even for a million keys. Both
are fast; pick by whether you need the order.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Keep keys sorted with `TreeMap`, and values unique and sorted with `TreeSet`, and say when a `HashMap` is the
  better choice.
- Count in one line with `merge(key, 1, Integer::sum)`, and explain why `get(key) + 1` throws for a new key.
- Rank a map by its values: stream its entries, `comparingByValue().reversed()`, a tie rule, `limit` and `getKey`.
- Read a type witness like `Map.Entry.<String, Integer>comparingByValue()` and know why it is needed.

Next, chapter 16: files and a command-line program, so Shelf can read a real file of loans.
:::
