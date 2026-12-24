:::step{type=story title="How can one loop lend a book and a DVD?"}
Shelf's library now lends DVDs too. A book goes home for 21 days, a DVD for 7. The desk has a pile of both, and
one loop must print how long each may stay out.

Here is the puzzle: a `Book` is not a `Dvd`, and a loop over a list can only have one type for its variable. Do
you write two loops? Ten loops, when the library adds magazines, games and maps?

No. You write down **what they have in common**, give it a name, and write the loop once for that name. In Java,
that written-down promise is an **interface**, and it is the idea every big Java program is built on.

:::mission
Write a promise called `Shape` and two classes that keep it, a rectangle and a circle. Then add up the area of any mix of
shapes, so that Shelf knows how much carpet the library floor needs.
:::
:::

:::step{type=concept title="A promise, written down" file="10-interfaces/Loans.java" line="5-8"}
Open `Loans.java`. Near the top (inside the class `Loans`, so the whole example fits in one file):

```java
interface Lendable {
    String name();
    int loanDays();
}
```

An interface is a list of methods with **no bodies**. It says: "anything that is `Lendable` can tell you its name
and its loan days". It does not say how; each kind of thing decides that for itself.

:::picture{name="plug-socket"}
An interface is a socket: any device with the right plug fits, whatever the device is.
:::
:::

:::step{type=try title="Two kinds of things, one loop" file="10-interfaces/Loans.java" line="10-27"}
Below the interface, two records **implement** it, each with its own answer:

```java
record Book(String name) implements Lendable {
    public int loanDays() {
        return 21;
    }
}

record Dvd(String name) implements Lendable {
    public int loanDays() {
        return 7;
    }
}
```

(A record's `name()` getter already keeps the first promise.) `main` puts both kinds in **one** list, and walks through it:

```java
List<Lendable> desk = List.of(new Book("The Hobbit"), new Dvd("Planet Earth"), new Book("Dune"));
for (Lendable item : desk) {
    System.out.println(item.name() + ": " + item.loanDays() + " days");
}
```

```bash run
cd /workspace/10-interfaces && java Loans.java
```

```text
The Hobbit: 21 days
Planet Earth: 7 days
Dune: 21 days
```

The loop variable is `Lendable item`. The loop has no idea which items are books and which are DVDs, and it does
not need to: each object answers `loanDays()` in its own way. That is called **polymorphism** (Greek for "many
shapes"): one call, a different behaviour for each kind of object. Add a `Magazine` tomorrow, and this loop works
for it without a single change.

**A first look at lists.** `List<Lendable>` is a **list**, and the angle brackets say what is in it. Chapter 11 is all about
lists. Until then, this much is enough: `List.of(...)` makes one, and a for-each loop visits its items, just as with an
array. If you would rather count, `desk.size()` says how many items there are, and `desk.get(0)` gives the first one. What
you know from arrays, `desk.length` and `desk[0]`, does not compile for a list.
:::

:::step{type=example title="Worked example: a promise and a class, each in its own file"}
The library also lends audio books and films, and its listening corner wants to know how long each of them plays. First comes
the promise, in a file called `Playable.java`:

```java
public interface Playable {
    int minutes();
}
```

Then a class that keeps it, in a file called `AudioBook.java`:

```java
public class AudioBook implements Playable {
    private final int chapters;
    private final int minutesEach;

    public AudioBook(int chapters, int minutesEach) {
        this.chapters = chapters;
        this.minutesEach = minutesEach;
    }

    @Override
    public int minutes() {
        return chapters * minutesEach;
    }
}
```

`new AudioBook(12, 25).minutes()` gives `300`: 12 chapters of 25 minutes. (The two files are only to read; they are not in
your project.)

1. In the interface, `minutes()` has a semicolon where a method has its braces. How the minutes are found is the business of
   each class.
2. `implements Playable` is the signature on the promise. Leave `minutes()` out, and `javac` refuses:
   `error: AudioBook is not abstract and does not override abstract method minutes() in Playable`. In plain words: you
   promised a `minutes()`, and there is none.
3. `@Override` tells Java "this method keeps a promise". Misspell it as `mintues()`, and you get a compile error,
   `method does not override or implement a method from a supertype`, instead of a silent second method that nobody calls.
4. The method must be `public`, because a promise is made to everybody. Without the word, Java says
   `minutes() in AudioBook cannot implement minutes() in Playable`.
5. One type, one file, the same name: when `AudioBook.java` speaks of `Playable`, Java looks for it in `Playable.java`.
:::

:::step{type=task task=areas title="Your turn: a promise, and two shapes that keep it"}
The library buys new carpet, so Shelf must know the area of every room. A room is a rectangle or a circle. The floor plan is
ready, in `Shapes.java`, but it does not compile yet. Java says `error: cannot access Shape`, and below it
`file does not contain class Shape`: it looked in the right file and found only a comment. Write what is missing.

1. **`Shape.java`**: the interface `Shape`. Its one promise is a method `area()` that takes nothing and gives back a
   `double`.
2. **`Rect.java`**: the class is there, but its `area()` gives back 0. Make it width times height, so that
   `new Rect(3, 4).area()` gives `12.0`.
3. **`Circle.java`**: the whole class `Circle`. It keeps the promise of `Shape`. It is made from a radius, a `double`, and its
   area is pi times the radius squared, with `Math.PI`. So `new Circle(3).area()` gives `28.274333882308138`.

`Rect.java` is a good model for the circle: private data, a constructor that fills it, and the method with `@Override`.

```bash run
cd /workspace/10-interfaces && java Shapes.java
```

The first two lines call your two `area()` methods. The reading room is 8 by 5 metres, so it must say `40.0`, and the round
room has a radius of 3, so it must say `28.274333882308138`. (The last line still says `0.0`: the adding up is your next
task.) Then press **Check**.

The usual slips: braces behind the promise, `double area() { }`, which Java refuses with
`error: interface abstract methods cannot have body`; and `radius * 2 * Math.PI`, which is the distance around the circle,
not its area. For a radius of 3 that gives 18.8. Squaring is `radius * radius`.
:::

:::step{type=predict title="Guess first"}
:::question
`List<Shape> plan = List.of(new Rect(2, 3), new Circle(1));` In `for (Shape s : plan)`, which `area()` runs for the
second item?
:::
- [ ] `Shape`'s own `area()`
- [x] `Circle`'s `area()`
- [ ] None: the loop only knows about `Shape`
:::explain
The variable's type is `Shape`, but the object is a `Circle`, and Java always runs the method of the real object.
`Shape`'s `area()` has no body at all.
:::
:::

:::step{type=task task=total_area title="Your turn: the whole floor"}
In `Shapes.java`, make `totalArea(shapes)` add up the areas of any list of shapes, rounded to two decimals (chapter
3's `Math.round(x * 100) / 100.0`). An empty list gives `0.0`.

It is the running total of chapter 5, over a list: walk through it with a for-each loop, as `Loans.java` does. A list with
`new Rect(3, 4)` and `new Circle(1)` gives `15.14` (12 + 3.14159...). With both tasks done, the last line of the program
adds up the two rooms, 40 and 28.274..., and prints `Library floor: 68.27 square metres`.

```bash run
cd /workspace/10-interfaces && java Shapes.java
```

Then press **Check**. The usual slip: rounding each area inside the loop and not the total. Three small corners of 1.004
square metres are 3.012 together, so the answer is `3.01`. Rounded one by one, each of them is 1.0, and the total says
`3.0`. Add everything first, then round once, at the end.
:::

:::step{type=try title="Compile once, run often" file="10-interfaces/Shapes.java" line="11-17"}
Your floor plan lives in four files, one type each: `Shape`, `Rect`, `Circle` and `Shapes`. That is how real Java projects
are laid out. You named one file, `java Shapes.java`, and Java found the other three by their names. (It does so since Java
22. An older Java stops with `cannot find symbol`.)

`java Shapes.java` compiles in memory, runs, and throws the compiled classes away. That is right for trying things
out. A finished program is **compiled once** and then run many times, often on a computer that never sees your source
files. Those are the two steps you met in chapter 1, now for a whole folder:

```bash run
cd /workspace/10-interfaces && javac -d out *.java && java -cp out Shapes
```

```text
Reading room: 40.0
Round room: 28.274333882308138
Library floor: 68.27 square metres
```

- `javac -d out *.java` compiles **every** `.java` file here, also one that `Shapes` does not use, and puts the
  `.class` files in a folder called `out`.
- `java -cp out Shapes` runs the class `Shapes`; `-cp` (the **class path**) tells Java where the `.class` files are.

This is how real projects are built, by hand or by a tool (chapter 17). From now on you do it this way when a program has
several files. For a single file, `java File.java` stays the quickest.
:::

:::step{type=concept title="The other way to share: extends" file="10-interfaces/Members.java" line="3-28"}
An interface shares a promise. Sometimes you want to share **code**, too. Open `Members.java` (shortened here):

```java
static class Member {
    final String name;
    Member(String name) { this.name = name; }
    int maxBooks() { return 5; }
    String describe() { return name + " may borrow " + maxBooks() + " books"; }
}

static class Student extends Member {
    Student(String name) { super(name); }

    @Override
    int maxBooks() { return 2; }
}
```

```bash run
cd /workspace/10-interfaces && java Members.java
```

```text
Asha may borrow 5 books
Kabir may borrow 2 books
```

`Student extends Member` means a student **is** a member: it gets `name` and `describe()` for free and changes only
what is different, the limit. `super(name)` calls the parent's constructor. And look at Kabir's line: the parent's
`describe()` called `maxBooks()`, and Java ran the **student's** version. Polymorphism again.

(Why `static class`? Both classes stand inside the class `Members`, so that the whole example fits in one file. `static` says
that they do not need a `Members` object to live in. A class in a file of its own never has the word.)
:::

:::step{type=try title="An abstract class: shared code, with a gap" file="10-interfaces/Items.java" line="3-37"}
An interface has only promises. `Member` has only finished code. Sometimes you want both: every item of the library gets the
same kind of label, and only the number of days on it differs. Open `Items.java` (shortened here):

```java
abstract static class Item {
    final String name;
    Item(String name) { this.name = name; }

    abstract int loanDays();

    String label() { return name + ": back within " + loanDays() + " days"; }
}

static class Dvd extends Item {
    Dvd(String name) { super(name); }

    @Override
    int loanDays() { return 7; }
}
```

```bash run
cd /workspace/10-interfaces && java Items.java
```

```text
Dune: back within 21 days
Planet Earth: back within 7 days
```

1. `abstract int loanDays();` is a promise without a body, as in an interface. Every child must write it, or Java refuses to
   compile the child.
2. `label()` is finished code, written once for all the children. It calls `loanDays()`, and Java runs the version of the
   real object.
3. An item that is neither a book nor a DVD has no answer for `loanDays()`. So Java never makes one: `new Item("Dune")` stops
   with `error: Item is abstract; cannot be instantiated`.

Now write a child of your own. A **magazine** goes back after 3 days. Copy the class `Dvd`, change what is different, and put a
`new Magazine("Stars and Planets")` on the desk in `main`. Run the file again, and the third line says
`Stars and Planets: back within 3 days`. The label came for free. Forget `loanDays()`, and Java reminds you:
`error: Magazine is not abstract and does not override abstract method loanDays() in Item`.

Three ways to share, then:

| You want to share | Use |
|---|---|
| only a promise | an interface |
| finished code, and the parent makes sense on its own | a class, and `extends` |
| finished code, with a gap for each child to fill | an `abstract` class, and `extends` |

A class can `extend` only **one** class, but `implement` as many interfaces as it likes. That is one reason most
Java teams reach for interfaces first and keep `extends` for real "is a" families.
:::

:::step{type=try title="Every object is an Object" file="10-interfaces/Anything.java" line="5-18"}
`Member` has no `extends`, and still it has a parent. When you write none, Java takes the class at the top of the
family tree, which is simply called **`Object`**. So every object you will ever make is an `Object`, and gets its
methods for free. You have met three of them: `toString()` (what `println` shows), `equals` and `hashCode`.

Open `Anything.java`, the library's lost-property box. Anything at all can be in there, so it is an array of `Object`:

```java
Object[] box = {"a blue scarf", new Book("Dune"), new Umbrella()};
for (Object thing : box) {
    System.out.println(thing);
    if (thing instanceof Book b) {
        System.out.println("  a book: put " + b.title() + " back on its shelf");
    }
}
```

```bash run
cd /workspace/10-interfaces && java Anything.java
```

```text
a blue scarf
Book[title=Dune]
  a book: put Dune back on its shelf
Umbrella@4206a205
```

1. **`println(thing)` calls `toString()`.** A string and a record have a readable one. `Umbrella` wrote none, so it uses
   the one from `Object`: the class name, an `@` and a code (yours may be another one).
2. **`thing instanceof Book b`** asks: is this thing a `Book`? If so, it gets a second name, `b`, of the type `Book`.
   You need that name: through `thing` you can only call what every object has. `thing.title()` does not compile
   (`error: cannot find symbol`, and below it `symbol: method title()`), because not everything has a title.

Now give the umbrella a voice. Add this method to the class `Umbrella` at the bottom of the file, and run it again:

```java
@Override
public String toString() {
    return "a " + colour + " umbrella";
}
```

The last line becomes `a red umbrella`. You replaced a method of the parent, just as `Student` replaced `maxBooks()`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What does an interface normally contain?
:::
- [ ] Finished code that all its classes share
- [x] Methods that each class must write itself
- [ ] Fields, with the values they start with
:::explain
An interface lists methods (normally without bodies), and each class that implements it writes the bodies. To share
finished code and fields, use a parent class and `extends`.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`java Shapes.java` runs the program too. What do you get from `javac -d out *.java` that it does not give you?
:::
- [ ] It finds the other files the program needs
- [ ] It runs `main` as soon as it has compiled everything
- [x] It keeps the compiled `.class` files, to run again later
:::explain
Both find the other files. But `java Shapes.java` compiles in memory and keeps nothing, while `javac` writes `.class`
files that you can run again, or give to somebody else. `javac` runs nothing by itself.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
How many classes can one class `extend`, and how many interfaces can it `implement`?
:::
- [x] One class, many interfaces
- [ ] Many classes, one interface
- [ ] One of each
:::explain
Java allows a single parent class but any number of interfaces: `class Dvd implements Lendable, Comparable<Dvd>`.
:::
:::

:::step{type=deep-dive title="Go deeper: default methods and sealed types"}
**Default methods.** Since Java 8, an interface can give a method a body with `default`:
`default boolean isShortLoan() { return loanDays() < 14; }`. Every `Lendable` gets it for free. That is how Java added
new methods to `List` without breaking every program that implemented it.

**Sealed interfaces.** `sealed interface Shape permits Rect, Circle` says these are the **only** shapes there will
ever be. Java then checks that a `switch` over a shape handles every kind (chapter 12 shows switch on types).

**Check first, then call the parent.** In a child class, `super(...)` used to be the very first line of the constructor,
always. Since Java 25 you may check the values before it:

```java
Student(String name) {
    if (name.isBlank()) {
        throw new IllegalArgumentException("a student needs a name");
    }
    super(name);
}
```

On Java 21 the same code stops with `error: call to super must be first statement in constructor`.

**Interfaces everywhere.** `List`, `Map`, `Comparable`, `Runnable`: most of the Java library you will meet next is
interfaces, and Spring Boot is built almost entirely on them.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write an interface, and classes or records that keep its promise with `implements` and `@Override`.
- Put different kinds of objects in one list and let each answer in its own way (polymorphism).
- Compile a program of several files with `javac -d out *.java` and run it with `java -cp out`.
- Share code with `extends` and `super`, leave a gap for the children with an `abstract` class, and say why interfaces
  usually come first.
- Say what every object gets from `Object`, and ask what an object is with `instanceof`.

:::photo{src="/lesson-images/java/java-10-sketch.webp" alt="Sketchnote: Interfaces. An interface lists methods, usually without bodies; each class that implements it writes its own version. Flow: interface Shape, Rect implements Shape, Circle implements Shape, a List of Shape called floor, s.area() for each. Remember: Java runs the method of the real object; @Override turns a misspelt method into a compile error; javac -d out *.java, then java -cp out Shapes; extends one class, implements many interfaces." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 11: collections, the lists, sets and maps that grow as you need.
:::
