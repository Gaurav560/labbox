:::step{type=story title="What happens when the array needs one more slot?"}
Chapter 8's arrays have one hard rule: the size is fixed when the array is made. Shelf's queue at the desk has
three people in it. A fourth walks in. The array has nowhere to put her.

You could make a bigger array and copy everyone across, every single time someone arrives. Java's own library
already did that work for you, carefully, in a family of classes called **collections**: lists that grow and
shrink, maps that find a value by its name in an instant, and sets that never hold the same thing twice.

:::mission
Write `topN`, which picks the n biggest numbers without disturbing the list it was given, and `count`, which
counts how often each word appears. Then build a class of your own that knows who is in the library.
:::
:::

:::step{type=try title="ArrayList: an array that grows" file="11-collections/Desk.java" line="11-16"}
In chapter 10 you walked through a list that was ready-made. Now you fill one yourself. Open `Desk.java`:

```java
List<String> queue = new ArrayList<>();
queue.add("Asha");
queue.add("Kabir");
queue.add("Riya");
queue.remove("Kabir");
System.out.println(queue + " " + queue.size() + " " + queue.get(0));
```

- `List<String>` reads "a list of strings". The type inside the **angle brackets** says what the list holds, and
  Java checks it: `queue.add(42)` will not compile (`error: no suitable method found for add(int)`).
- `new ArrayList<>()` makes an empty list. The empty `<>` (the "diamond") means "the same type as on the left".
- `add` puts a value at the end, `remove` takes one out, `size()` counts, `get(i)` reads position i (from 0,
  as always). Since Java 21 there are also `getFirst()` and `getLast()`.

```bash run
cd /workspace/11-collections && java Desk.java
```

```text
[Asha, Riya] 2 Asha
4 null false
2 true
```

The first line is the queue after Kabir left. Unlike an array, a list prints its values: no `[I@` mystery here. The other
two lines come from a map and a set, which you will meet in a moment. First, a strange rule about numbers in lists.
:::

:::step{type=concept title="List<Integer>, not List<int>" file="11-collections/RemoveTrap.java" line="7-11"}
Collections hold **objects** only, and `int` is not an object. So for numbers you write `List<Integer>`: `Integer`
is the object version of `int`. (With `List<int>` Java says only `error: unexpected type`, and below it `required: reference`
and `found: int`. In plain words: a class belongs between the angle brackets.) Java converts between the two by itself (that is
called **boxing**), so `fines.add(5)` just works.

Nearly always, you will not notice. Once, you will. Open `RemoveTrap.java`:

```java
List<Integer> fines = new ArrayList<>(List.of(5, 9, 1));
fines.remove(1);
System.out.println(fines);
```

Before you run it: the list holds a 1, so surely the 1 disappears?

```bash run
cd /workspace/11-collections && java RemoveTrap.java
```

```text
[5, 1]
[1]
```

The 9 vanished. `remove(1)` took out the value at **position** 1, not the value 1. A list has two `remove` methods, one taking a
position (`int`) and one taking an object, and a plain `1` is an `int`. To remove the **value**, pass an object:
`fines.remove(Integer.valueOf(5))`, which made the second line.
:::

:::step{type=example title="Worked example: sort a copy, not the original"}
Sorting a list changes that list in place. A method that sorts the list it was given wrecks the caller's data
(the same lesson as arrays in chapter 8). So copy first, and sort the copy. Here are four waiting times at the desk, in
minutes. What were the two shortest?

```java
List<Integer> waits = new ArrayList<>(List.of(12, 3, 25, 7));
List<Integer> copy = new ArrayList<>(waits);
copy.sort(Comparator.naturalOrder());
System.out.println(waits + " " + copy + " " + copy.subList(0, 2));
```

```text
[12, 3, 25, 7] [3, 7, 12, 25] [3, 7]
```

1. `new ArrayList<>(waits)` builds a **new** list with the same values. The original stays as it was: look at the
   first list in the output.
2. `sort` wants to know the order. `Comparator.naturalOrder()` is smallest first, and `Comparator.reverseOrder()` is the
   other way round. (`Comparator` needs its own import: `import java.util.Comparator;`.)
3. `subList(0, 2)` shows the positions from 0 up to, not including, 2. The list has 4 values, so `subList(0, 5)` stops
   with `IndexOutOfBoundsException: toIndex = 5`. When the number comes from somebody else, look first how many there
   are. `Math.min(a, b)` gives the smaller of two numbers.
:::

:::step{type=task task=top_n title="Your turn: the n biggest numbers"}
Open `ListTools.java` and make `topN(numbers, n)` give back the n biggest numbers, **biggest first**, without
changing the list it was given.

`topN([72, 45, 90, 66], 2)` gives `[90, 72]`. Asking for more numbers than there are gives them all, and `n = 0`
gives an empty list. Equal numbers count one by one: `topN([5, 9, 9], 2)` gives `[9, 9]`.

The file imports only `List` so far. `ArrayList` and `Comparator` each need a line of their own at the top.

```bash run
cd /workspace/11-collections && java ListTools.java
```

It prints `[90, 72]` when you are done. Then press **Check**.

The usual slips: sorting `numbers` itself. Here that does not just change the caller's list, it
crashes: `main` passes a `List.of(...)`, which refuses changes, so the sort throws
`java.lang.UnsupportedOperationException` (see Go deeper). And forgetting the list that is shorter than `n`: that is the
`toIndex` crash from the example.
:::

:::step{type=concept title="HashMap and HashSet: find it by name" file="11-collections/Desk.java" line="18-25"}
Back in `Desk.java`, a **map** remembers which shelf each book is on:

```java
Map<String, Integer> shelfOf = new HashMap<>();
shelfOf.put("Dune", 3);
shelfOf.put("The Hobbit", 1);
shelfOf.put("Dune", 4);
System.out.println(shelfOf.get("Dune") + " " + shelfOf.get("Emma") + " " + shelfOf.containsKey("Emma"));
```

:::picture{name="phone-book" code='shelfOf.get("Dune")'}
A map is a phone book: you look a value up by its key, without reading every page.
:::

A map holds **key-value pairs**: the key is the title, the value the shelf. Each key appears only once, so the second
`put("Dune", 4)` **replaced** the 3. That is why line two said `4 null false`: Dune is on shelf 4; `get` of a key
that is not there gives `null`, not an error; and `containsKey` asks politely first.

A **set** is a bag that keeps one of each. `new HashSet<>(List.of("Asha", "Riya", "Asha", "Asha"))` holds just two
names, which is line three: `2 true`. An empty `new HashSet<>()` grows with `add`, like a list, and a name that is in it
already changes nothing.

Why "Hash"? A `HashMap` does not search through every key. It turns the key into a number (its **hash code**) that
says where to look. We timed it in the lab machine, after letting Java warm up, with the keys in a random order. A million
`get` calls took about 1 ms in a map of 10 keys, and about 35 ms in a map of a million keys. That is slower, because a
big map no longer fits in the processor's small, fast memory, but nowhere near a hundred thousand times slower.

Now the same question to a **list** of a million numbers. `contains` has to read from the front until it meets the
number, and one single call took about 0.4 ms. In that time, the map answers about 10,000 questions. That is why you
reach for a map or a set whenever you look things up.
:::

:::step{type=example title="Worked example: copies per title"}
Donations arrive as pairs, and the same title can come twice. Add up the copies of each title:

```java
Map<String, Integer> stock = new HashMap<>();
String[] titles = {"Dune", "Emma", "Dune"};
int[] copies = {2, 1, 3};
for (int i = 0; i < titles.length; i++) {
    stock.put(titles[i], stock.getOrDefault(titles[i], 0) + copies[i]);
}
System.out.println(stock);
```

```text
{Dune=5, Emma=1}
```

1. `getOrDefault(key, 0)` reads the total so far, or 0 the first time a title shows up.
2. Add this donation, and `put` the new total back, replacing the old one.

Counting is the same idea, adding 1 each time instead of the copies.

And how do you visit every pair of a finished map? Walk through its keys, and ask for the value of each one:

```java
for (String title : stock.keySet()) {
    System.out.println(stock.get(title) + " x " + title);
}
```

```text
5 x Dune
1 x Emma
```
:::

:::step{type=predict title="Guess first"}
:::question
`m` is an empty `HashMap<String, Integer>`. After `m.put("Emma", 1); m.put("Emma", 2);`, what does `m.get("Emma")`
give?
:::
- [ ] `1`
- [x] `2`
- [ ] `3`
:::explain
A key can only appear once, and the second `put` **replaced** the 1. It does not add. To add, read the old number first
and put the new total back, as with the donations above.
:::
:::

:::step{type=task task=word_counts title="Your turn: count each word"}
Open `WordCounter.java` and make `count(words)` give back a map of each word, in **lower case**, to how many times it
appears. Capitals should not matter: `Jelly` and `JELLY` are the same word.

`count([jelly, Cookie, JELLY, jelly])` gives `{cookie=1, jelly=3}` (a `HashMap` may print the pairs in any order),
and no words give an empty map.

```bash run
cd /workspace/11-collections && java WordCounter.java
```

It prints the two pairs when you are done. Then press **Check**. The usual slip: counting before lowering, so `Jelly`,
`JELLY` and `jelly` become three keys. Lower the word first, then use it as the key everywhere.
:::

:::step{type=try title="A library that owns its books" file="11-collections/Library.java" line="5-27"}
So far, the books of this course lay around in loose variables. In a real program one object is in charge of them. Open
`Library.java` (shortened here):

```java
public class Library {
    private final List<Book> books = new ArrayList<>();

    public void add(Book book) {
        books.add(book);
    }

    public Book find(String title) {
        for (Book book : books) {
            if (book.title().equals(title)) {
                return book;
            }
        }
        return null;
    }
}

record Book(String title, int pages) { }
```

`main` makes a library, adds Dune and Emma, and asks three questions:

```bash run
cd /workspace/11-collections && java Library.java
```

```text
1086 pages
Book[title=Emma, pages=474]
null
```

1. The field `books` holds **other objects**. The library **has** books, just as a book has a title. (In chapter 10, a student
   **is** a member. "Is a" asks for `extends`, "has a" for a field, and "has a" is far more common.)
2. The list is `private`, like the balance in chapter 9. Nobody outside can empty it by mistake: they ask the library, with
   `add`, `find` and `totalPages`. (`final` says that it is always the same list. What is in it may change.)
3. `find` gives back the book itself, or `null` when there is none, like `get` of a map. So look before you use the answer:
   `library.find("It").pages()` ends in a `NullPointerException`.
4. `totalPages()` is a running total over the books. A question about **all** the books belongs in the library, a question
   about one book belongs in the book.

Now add a method of your own: `count()`, which gives back how many books there are. Its body needs one line. Print its answer
in `main`, and it must say 2.
:::

:::step{type=task task=visitors title="Your turn: who is in the library?" file="11-collections/Visitors.java" line="5"}
At closing time, the librarian asks two questions. Is anybody still inside? And how many different people came today? Everybody
holds a card to the reader at the door, on the way in and on the way out, so a program can know.

Write this program: a class `Visitors`, whose object is one day at the door. Its four methods are in `Visitors.java` already,
still empty:

| Method | What it does | What it gives back |
|---|---|---|
| `enter(name)` | somebody comes in | `true`; or `false` when that person is inside already |
| `leave(name)` | somebody goes out | `true`; or `false` when that person is not inside |
| `inside()` | nothing changes | the names of everybody who is inside now, in the order in which they came in |
| `people()` | nothing changes | how many different people came today |

This is a short day. The two columns on the right say what `inside()` and `people()` give after each call:

| Call | gives | `inside()` | `people()` |
|---|---|---|---|
| `enter("Asha")` | `true` | `[Asha]` | 1 |
| `enter("Kabir")` | `true` | `[Asha, Kabir]` | 2 |
| `enter("Asha")` | `false` | `[Asha, Kabir]` | 2 |
| `leave("Asha")` | `true` | `[Kabir]` | 2 |
| `leave("Riya")` | `false` | `[Kabir]` | 2 |
| `enter("Asha")` | `true` | `[Kabir, Asha]` | 2 |

Three more things must be right:

- When the answer is `false`, nothing has changed.
- Every `new Visitors()` is a new day. Nobody is inside, nobody has come yet, and yesterday's object still knows its own day.
- Somebody may sort the list from `inside()`, or empty it. The object must not notice.

This time you choose the way. What does the object have to remember, and in what? Nobody has written the fields for you.

```bash run
cd /workspace/11-collections && java Visitors.java
```

`main` plays the short day of the table. When you are done, it prints this:

```text
true true false
true false true
[Kabir, Asha] 2
```

Then press **Check**. It plays longer days, and several of them at once.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
Which collection fits "every member's id, each one only once, and I only need to ask whether an id is there"?
:::
- [ ] `ArrayList`
- [ ] `HashMap`
- [x] `HashSet`
:::explain
A set keeps one of each and answers `contains` fast. A list would hold the same id twice and has to read from the
front. A map would fit if each id also needed a value.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
On a `List<Integer>` holding `[7, 3, 1]`, what does `remove(1)` remove?
:::
- [ ] The 7
- [x] The 3
- [ ] The 1
:::explain
With an `int` argument, `remove` means a position, and position 1 is the second place: the 3.
`remove(Integer.valueOf(1))` removes the value 1.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `shelfOf.get("Emma")` give when the map has no key `"Emma"`?
:::
- [x] `null`
- [ ] `0`
- [ ] It throws an exception
:::explain
A missing key gives `null`. Use `getOrDefault` or `containsKey` when that matters.
:::
:::

:::step{type=deep-dive title="Go deeper: unchangeable lists, order, and the big three"}
**List.of cannot change.** `List.of(1, 2)` makes a list that refuses changes: `add(3)` throws
`UnsupportedOperationException`. That is a feature: share it, and nobody can break it. Wrap it in
`new ArrayList<>(...)` when you need to change it.

**Order.** A `HashMap` or `HashSet` keeps no particular order. `LinkedHashMap` keeps the order you added things in;
`TreeMap` keeps keys sorted.

**One import for all of them.** `Desk.java` starts with six import lines. Since Java 25, a single line
`import module java.base;` does the same job: it brings in every class of Java's basic library, so lists, maps, files and
more. You will still see the single lines in nearly all code, because they show at a glance what a file uses.

**Changing while looping.** Removing from a list inside a `for (x : list)` loop is a bug, and a sneaky one. In a list of
three, removing the first item throws a `ConcurrentModificationException`. But removing the second-to-last item makes the
loop stop early with **no error**: `[1, -2, -3]`, meant to lose both negatives, quietly ends as `[1, -3]`. Use
`list.removeIf(x -> x < 0)` instead (chapter 14 explains the arrow).

**The big three.** `List`, `Set` and `Map` are interfaces (chapter 10), and `ArrayList`, `HashSet` and `HashMap` are
classes that implement them. That is why you write `List<String> queue = new ArrayList<>()`: the rest of the
program only depends on the promise, so swapping in a `LinkedList` later changes one line.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Use `ArrayList` for a growing list: `add`, `get`, `remove`, `size`.
- Write `List<Integer>`, not `List<int>`, and avoid the `remove(1)` trap.
- Sort a copy, never the caller's list, and take a safe `subList`.
- Look things up with `HashMap` (`put`, `get`, `getOrDefault`) and keep one of each with `HashSet`.
- Build a class that holds other objects, and answer questions about all of them in one place.
- Decide for yourself what an object has to remember, and in which collection.

:::photo{src="/lesson-images/java/java-11-sketch.webp" alt="Sketchnote: Collections. ArrayList grows as you add; HashMap finds a value by its key; HashSet keeps one of each. Flow: a Map of String to Integer called counts, lower the word, getOrDefault(word, 0), plus 1 and put it back, cookie=1 and jelly=3. Remember: collections hold objects, List of Integer not List of int; remove(1) on a list of numbers removes position 1; sort a copy, never the list you were given; a missing key gives null from get." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 12: generics, records and enums, the types that make Shelf's data safe.
:::
