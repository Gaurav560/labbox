:::step{type=story title="How many lines does it take to say 'sort by length'?"}
Before 2014, telling Java "sort these titles by their length" took six lines of ceremony: a whole unnamed class,
an `@Override`, a method with all its types, just to say one small thing, `a.length() - b.length()`.

Then Java 8 arrived, in 2014, with **lambdas**, and the same rule shrank to one line. It is often called the
biggest change to the language since it was born, and it brought **streams** with it: a way to say "the overdue books, titles in
capitals, sorted" almost exactly as you would say it in English.

Today Shelf learns to talk like that.

:::mission
Write `passing`, which keeps the marks of 40 or more with one stream, and `sortByLength`, which sorts words by
length with a tie rule of its own.
:::
:::

:::step{type=try title="One rule, three eras of Java" file="14-lambdas-and-streams/OldAndNew.java" line="8-22"}
Open `OldAndNew.java`. It sorts the same list three times:

```java
titles.sort(new Comparator<String>() {
    @Override
    public int compare(String a, String b) {
        return a.length() - b.length();
    }
});

titles.sort((a, b) -> b.length() - a.length());

titles.sort(Comparator.comparing(String::length));
```

```bash run
cd /workspace/14-lambdas-and-streams && java OldAndNew.java
```

```text
[It, Emma, Dune, Ulysses]
[Ulysses, Emma, Dune, It]
[It, Emma, Dune, Ulysses]
```

1. **2004 style** (Java 5 added the `<String>` part that year): an *anonymous class*, a class with no name,
   written and used in one place, that implements the `Comparator` interface (chapter 10) on the spot. A comparator's
   `compare` gives back a negative number when `a` should come first, a positive one when `b` should, and 0 for a
   tie; `a.length() - b.length()` does exactly that.
2. **A lambda**: `(a, b) -> b.length() - a.length()` is the same `compare` method with everything obvious left out.
   This one sorts longest first.
3. **A method reference**: `String::length` means "call `length()` on each one", and `Comparator.comparing` builds
   the whole comparator from it.
:::

:::step{type=concept title="A lambda is a method without a name"}
Read a lambda in two halves, around the arrow:

```java
(a, b) -> b.length() - a.length()
```

- Left of `->`: the **parameters**. Java works out their types from where the lambda is used.
- Right of `->`: the **body**. One expression is returned automatically; longer bodies use `{ }` and `return`.
- `pages -> pages > 500` has one parameter, so it needs no brackets.

Where can a lambda go? Anywhere Java expects an interface with exactly **one** method to fill in, like
`Comparator` (`compare`) or `Predicate` (`test`). The lambda *is* that one method. That is the whole trick: lambdas
are built on the interfaces you met in chapter 10.
:::

:::step{type=concept title="A stream is a conveyor belt" file="14-lambdas-and-streams/Pipeline.java" line="14-20"}
Open `Pipeline.java`. Shelf has four books, some overdue:

```java
List<String> late = books.stream()
        .filter(b -> b.overdue())
        .map(b -> b.title().toUpperCase())
        .sorted()
        .toList();
```

Read it top to bottom, like a sentence: *take the books; keep the overdue ones; turn each into its title in capitals;
sort them; make a list.*

:::picture{name="conveyor-belt"}
A stream is a conveyor belt: each station does one small job, and items flow through them in order.
:::

- `stream()` puts the items on the belt.
- `filter` keeps the items for which the lambda says `true`.
- `map` turns each item into something else: here a `Book` becomes a `String`.
- `sorted` puts them in order, and `toList()` collects what reaches the end into a new list.
:::

:::step{type=try title="Run the pipeline" file="14-lambdas-and-streams/Pipeline.java" line="14-25"}
Run it. The first line of the output is the list that this pipeline made:

```bash run
cd /workspace/14-lambdas-and-streams && java Pipeline.java
```

```text
[DUNE, IT, ULYSSES]
3 overdue, 2954 pages in all
4
```

The second line used two more stations that end a stream with a single value: `count()`, and `mapToInt(...)`
followed by `sum()`. `Book::overdue` and `Book::pages` are method references again.

And the last line matters most: `books` still has 4 books. A stream never changes the list it came from. It
builds something **new**, which is exactly the habit chapters 8 and 11 taught by hand.
:::

:::step{type=example title="Worked example: the long titles, shortest first"}
Keep the titles longer than 3 letters, shortest first:

```java
List<String> titles = List.of("Ulysses", "It", "Emma", "Dune");
List<String> longOnes = titles.stream()
        .filter(t -> t.length() > 3)
        .sorted(Comparator.comparing(String::length))
        .toList();
// [Emma, Dune, Ulysses]
```

1. `filter` drops `It`.
2. `sorted(...)` takes a comparator: by length.
3. Look at the tie. `Emma` and `Dune` both have 4 letters, and they stay in the order they arrived. Java's sort is
   **stable**: it never swaps equal items. If you want ties in a particular order, you must say so. A later step in this
   chapter shows how.
:::

:::step{type=predict title="Guess first"}
:::question
What does this print?

```java
List<Integer> marks = new ArrayList<>(List.of(72, 30, 90));
List<Integer> high = marks.stream().filter(m -> m > 50).toList();
System.out.println(marks.size() + " " + high.size());
```
:::
- [ ] `2 2`
- [x] `3 2`
- [ ] `3 3`
:::explain
`filter` builds a new list with 72 and 90; the original list still has all 3 marks.
:::
:::

:::step{type=task task=passing title="Your turn: the passing marks"}
Open `Streams.java` and make `passing(marks)` give back the marks of **40 or more**, in their original order, with
one stream.

`passing([72, 30, 90, 40, 39])` gives `[72, 90, 40]`.

```bash run
cd /workspace/14-lambdas-and-streams && java Streams.java
```

Right now it prints `[]` and the words in their original order. When you are done, the first line is `[72, 90, 40]`. Then
press **Check**.

You could do this with a loop and an `if`, as in chapter 5. Here the point is the stream, so Check asks for one. The usual
slips:

- `m > 40`, which drops the 40 (the task says 40 **or more**).
- `marks.filter(...)`. A list has no `filter`, so Java says `cannot find symbol`. First put the items on the belt, with
  `stream()`.
- No last station. `error: incompatible types: Stream<Integer> cannot be converted to List<Integer>` means that the belt is
  still running: `toList()` is missing at the end.
:::

:::step{type=concept title="Lazy: nothing happens until you ask" file="14-lambdas-and-streams/Lazy.java" line="7-13"}
Here is something curious. Open `Lazy.java`: its `filter` prints every title it checks.

```java
Stream<String> s = List.of("Dune", "Emma", "It").stream()
        .filter(t -> {
            System.out.println("  checking " + t);
            return t.length() > 2;
        });
System.out.println("pipeline built");
System.out.println(s.findFirst().get());
```

```bash run
cd /workspace/14-lambdas-and-streams && java Lazy.java
```

```text
pipeline built
  checking Dune
Dune
```

`pipeline built` came **first**: building the pipeline checked nothing at all. Streams are **lazy**. The work only
starts when a final step (`toList`, `count`, `findFirst`) asks for a result. And `Emma` and `It` were never checked,
because `findFirst` had its answer after one item. With a million books, that laziness is a gift.

(`findFirst()` hands you a small box, an `Optional`, because a stream may be empty and then there is no first item. `get()`
takes the answer out of the box. Go deeper has a safer way.)
:::

:::step{type=example title="Worked example: sort your own books, by any rule" file="14-lambdas-and-streams/SortBooks.java" line="7-33"}
A list of words can be sorted, because Java knows which of two words comes first. Which of two **books** comes first? By
title? By author? By pages? Only you can say. Open `SortBooks.java`. It puts three books into a list, and sorts them three
times:

```java
shelf.sort(Comparator.comparing(Book::pages));
System.out.println(titles(shelf));

shelf.sort(Comparator.comparing(Book::author)
        .thenComparing(Book::title));
System.out.println(titles(shelf));

shelf.sort(Comparator.naturalOrder());
System.out.println(titles(shelf));
```

```bash run
cd /workspace/14-lambdas-and-streams && java SortBooks.java
```

```text
[Persuasion, Emma, Dune]
[Emma, Persuasion, Dune]
[Dune, Emma, Persuasion]
```

1. **One rule.** `Comparator.comparing(Book::pages)` compares two books by their pages, so the thinnest comes first.
2. **A second rule, for ties.** By author, Emma and Persuasion are equal, because Jane Austen wrote both.
   `.thenComparing(Book::title)` is asked **only** for such a tie. In its brackets goes a method reference, or a whole
   comparator, such as chapter 11's `Comparator.naturalOrder()` and `Comparator.reverseOrder()`.
3. **An order of its own.** `naturalOrder()` works for numbers and words, because they can say which of two comes first. A
   book can learn it: it keeps the promise of the interface `Comparable`, one method called `compareTo`.

```java
record Book(String author, String title, int pages) implements Comparable<Book> {
    @Override
    public int compareTo(Book other) {
        return title.compareTo(other.title());
    }
}
```

Like `compare` at the start of this chapter, it gives back a negative number when this book comes first, a positive one when
the other one does, and 0 for a tie. Here the titles decide. Without `implements Comparable<Book>`, the third `sort` does not
compile. Give a class one natural order, the one people expect, and write comparators for all the others.

The same rules go into a stream: `books.stream().sorted(Comparator.comparing(Book::author))`.

**Use the method reference, not a lambda, in front of `thenComparing`.** With `Comparator.comparing(b -> b.author())` in
that place, Java loses track of what `b` is, and stops with `error: cannot find symbol`, `symbol: method author()`,
`location: variable b of type Object`.
:::

:::step{type=task task=sort_by_length title="Your turn: shortest first, ties alphabetical"}
In `Streams.java`, make `sortByLength(words)` give back the words **shortest first**, and words of the same length in
**alphabetical** order. The list it was given must not change.

`sortByLength([banana, fig, apple, kiwi, date])` gives `[fig, date, kiwi, apple, banana]`: `date` comes before
`kiwi` because d comes before k.

Before you type, say it in words. What is the first rule? What is the second rule, and when does it speak?
(`Streams.java` does not know `Comparator` yet. It needs its import at the top, as in chapter 11:
`import java.util.Comparator;`.)

```bash run
cd /workspace/14-lambdas-and-streams && java Streams.java
```

Then press **Check**.

The usual slips: the two rules the other way round, alphabetical first, which gives
`[apple, banana, date, fig, kiwi]`: the length rule never gets a say, because no two words tie alphabetically. And
`words.sort(...)` on the list itself: `main` passes a `List.of(...)`, which refuses changes, so it throws
`UnsupportedOperationException`. Sort a stream, or a copy.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does `map` do in a stream?
:::
- [ ] Keeps some items and drops others
- [x] Turns each item into a new value
- [ ] Puts the items into a `HashMap`
:::explain
`filter` keeps or drops; `map` turns each item into something else, like a `Book` into its title. It has nothing to do
with the maps of chapter 11: "to map" is an old word from mathematics for this kind of turning.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Where can a lambda be used?
:::
- [ ] Only inside the brackets of methods that belong to streams
- [ ] Anywhere a value is expected, even for an `int`
- [x] Where an interface with one method to fill in is expected
:::explain
A lambda fills in that single method: `compare` for a `Comparator`, `test` for a `Predicate`. `titles.sort(...)` at the
start of this chapter took one too, and that was no stream.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
A stream pipeline has `filter` and `map`, but no final step like `toList()`. How many items does it process?
:::
- [ ] All of them
- [x] None
- [ ] Only the first
:::explain
Streams are lazy: without a final step that asks for a result, nothing runs at all.
:::
:::

:::step{type=deep-dive title="Go deeper: collectors, Optional and parallel streams"}
**Collectors.** `collect(Collectors.groupingBy(Book::overdue))` splits books into a map of `true` and `false` lists;
`Collectors.joining(", ")` glues strings together. Chapter 11's word counter is one line with
`groupingBy(w -> w, Collectors.counting())`.

**Optional.** `findFirst()` gives an `Optional<String>`: a box that may be empty, because a stream can have no items.
`.get()` on an empty one throws; `.orElse("none")` is safer. It is Java's answer to the `null` problem from chapter 9.

**Variables around a lambda.** A lambda may read a variable of the method it stands in, but only one that never changes.
Try to count with `n = n + 1` in a lambda, and Java stops with `error: local variables referenced from a lambda expression
must be final or effectively final`. ("Effectively final" means: nobody changes it, even if the word `final` is not there.)
For counting and adding up, a stream has `count()` and `sum()`.

**Parallel streams.** `parallelStream()` splits the work across processor cores. It only pays off for big, slow work,
and only when the lambdas do not change shared variables.

**Where lambdas came from.** The idea is from mathematics: Alonzo Church's lambda calculus, in the 1930s. The Greek
letter λ is why they are called lambdas, in Java and in nearly every language today.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write lambdas (`m -> m >= 40`, `(a, b) -> ...`) and method references (`String::length`).
- Build stream pipelines with `filter`, `map`, `sorted`, `toList`, `count` and `mapToInt(...).sum()`.
- Sort your own objects with `Comparator.comparing`, give ties a rule with `thenComparing`, and give a class an order of its
  own with `Comparable`.
- Explain why streams never change their source, and why they are lazy.

:::photo{src="/lesson-images/java/java-14-sketch.webp" alt="Sketchnote: Lambdas and streams. A lambda is a method with no name; a stream passes items through steps and builds something new. Flow: books.stream(), filter by overdue, map to the title, sorted(), toList(). Remember: filter keeps items, map turns each item into a new value; a stream never changes the list it came from; streams are lazy, nothing runs until a final step; thenComparing gives ties a rule." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 15: sorted maps and rankings, so Shelf can count a week of loans and find the most borrowed books.
:::
