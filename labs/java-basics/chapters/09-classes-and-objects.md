:::step{type=story title="What if Java had a type called Book?"}
Java comes with types: `int`, `String`, arrays. It has never heard of a book. Yet Shelf is all about books: each
one has a title, a number of copies on the shelf, and things you can do with it, like borrow it.

Architects solved this problem long before programmers: draw the plan **once**, and build as many houses from it
as you like. A class is that plan; every `new` builds one more house.

:::photo{src="/lesson-images/java/blueprint.webp" alt="A blue architectural blueprint drawing of a tall building, with white lines and a title block in the corner" credit="Warner, Burns, Toan and Lunde" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Original_Blueprint_of_United_States_National_Agricultural_Library.jpg"}
A blueprint of the US National Agricultural Library. The plan describes the building once; builders then make the real thing from it. In Java the class is the plan, and each new Book is one real thing built from it.
:::

So you make your own type. In Java that is a **class**, and you have been writing one in every chapter without
using its real power: until now, every class was just a box for static methods. Today you create **objects**:
real books, each with its own data, that protect themselves from bad changes.

:::mission
Finish `Point`, a record that knows the distance to another point, and `BankAccount`, an object that refuses
bad deposits and withdrawals.
:::
:::

:::step{type=concept title="A class is a blueprint; objects are what you build" file="09-classes-and-objects/Book.java" line="2-21"}
Open `Book.java`:

```java
public class Book {
    private final String title;
    private int copies;

    public Book(String title, int copies) {
        this.title = title;
        this.copies = copies;
    }

    public boolean borrow() {
        if (copies == 0) {
            return false;
        }
        copies = copies - 1;
        return true;
    }
}
```

- **Fields** (`title`, `copies`) are the data every book carries. `private` means only code inside `Book` can touch
  them; `final` means the title can never change after the book is made.
- The **constructor** (`public Book(...)`, same name as the class, no return type) sets up a new book. `this.title`
  means "this object's title field", as opposed to the parameter `title`.
- `borrow()` is a method **without** `static`: it works on one particular book, using that book's own `copies`.

Notice what is missing: the word `static`. Static methods belong to the class; these methods belong to each
object.

:::picture{name="blueprint-houses"}
A class is a blueprint and objects are the houses built from it: one plan, each house with its own furniture.
:::
:::

:::step{type=try title="Two books, two shelves" file="09-classes-and-objects/Book.java" line="24-29"}
The `main` at the bottom creates two books with `new`:

```java
Book hobbit = new Book("The Hobbit", 2);
Book dune = new Book("Dune", 1);
hobbit.borrow();
```

Run it:

```bash run
cd /workspace/09-classes-and-objects && java Book.java
```

```text
The Hobbit (1 on the shelf)
Dune (1 on the shelf)
true false
```

Borrowing *The Hobbit* changed only the Hobbit: each object keeps its own `copies`. The last line borrows Dune
twice. The first `borrow()` says `true` (1 copy became 0), and the second says `false`. The book protected itself: the
only way to change `copies` is through `borrow()`, and `borrow()` refuses to go below zero. Try to reach the field from
outside, and `javac` stops you:

```text
P.java:2: error: copies has private access in Book
    b.copies = 5;
     ^
1 error
```

(We put the line `b.copies = 5;` into another class, in a small file `P.java` next to `Book.java`, and compiled it.)

That idea, objects guarding their own data behind methods, is called **encapsulation**. It is why a `Book` can never
end up with -3 copies, however badly the rest of the program behaves.
:::

:::step{type=concept title="What new really does"}
Creating an object is a little journey. Press Play:

:::diagram{name="java-object-creation"}
new makes an empty object, the constructor fills its fields, and the variable gets a reference to it.
:::

The variable `hobbit` does not contain the book; it holds a **reference** to it, just like strings (chapter 7) and
arrays (chapter 8). That is why the same rules apply: `Book other = hobbit;` gives the same book a second name.
:::

:::step{type=example title="Worked example: an object that protects itself"}
A shelf that never holds more than 40 books:

```java
public class Shelf {
    private int books;

    public int getBooks() {
        return books;
    }

    public void add(int count) {
        if (count <= 0 || books + count > 40) {
            throw new IllegalArgumentException("cannot add " + count);
        }
        books = books + count;
    }
}
```

1. `books` is `private`, so the outside world can only **read** it, through `getBooks()`. A method that only hands out
   a field is called a **getter**.
2. `add` checks first and **throws** when the number is bad (chapter 8 showed `throw`). With 30 books on the shelf,
   `add(20)` stops with `IllegalArgumentException: cannot add 20`, and there are still 30: checking before changing
   anything means a refused call leaves the object exactly as it was.
3. Only then does it change the field.

Check, throw, and only then change: your `BankAccount` needs the same three moves, with its own rules.
:::

:::step{type=predict title="Guess first"}
:::question
`a` and `b` are two `new BankAccount("Asha")` objects. After `a.deposit(500)`, what is `b.getBalance()`?
:::
- [x] `0`
- [ ] `500`
- [ ] `null`, because nothing was stored yet
:::explain
Two `new` calls made two separate objects, each with its own `balance` field. A number field starts at 0, just like the
slots of a new `int` array.
:::
:::

:::step{type=task task=bank_account title="Your turn: an account that refuses bad amounts"}
Open `BankAccount.java` and finish `deposit` and `withdraw`:

- `deposit(amount)` adds the amount; zero or a negative amount throws an `IllegalArgumentException`.
- `withdraw(amount)` takes the amount out; a zero or negative amount, or more than the balance, throws an
  `IllegalArgumentException` and leaves the balance as it was.

After `deposit(500)` and `withdraw(200)`, `getBalance()` is `300`; `withdraw(1000)` then throws, and the balance stays
`300`.

```bash run
cd /workspace/09-classes-and-objects && java BankAccount.java
```

Right now it prints `Asha has 0` and `1000 was taken out`: the empty methods accept everything and do nothing.
When you are done, it prints `Asha has 300` and `refused, still 300`. (The `try` and `catch` at the bottom of the file
mean: "run this, and if it throws, go on here". Chapter 13 explains them. You need not touch them.) Then press
**Check**.

The usual slips: subtracting first and checking afterwards, so a refused withdrawal still changed the balance
(check, throw, and only then change); `amount >= balance`, which refuses taking out exactly everything (allowed:
the balance may reach 0); or letting a deposit of 0 through.
:::

:::step{type=concept title="Records: classes for plain data" file="09-classes-and-objects/Where.java" line="2"}
Many classes just carry a few values: a point, a date, a shelf location. Writing fields, a constructor and getters
for each is tedious, so Java has **records** (since Java 16, 2021). Open `Where.java`:

```java
public record Where(String title, int shelf) { }
```

That one line gives you private final fields, a constructor, getters named like the fields (`title()`,
`shelf()`), a readable `toString`, and an `equals` that compares the values (with its partner `hashCode`; chapter 19
shows why those two belong together). The `main` in `Where.java` makes `w`, a book on shelf 3, and tries them:

```bash run
cd /workspace/09-classes-and-objects && java Where.java
```

```text
Where[title=Dune, shelf=3]
Dune 3
true
```

The first line is `System.out.println(w)`. The second is `w.title() + " " + w.shelf()`. The third asks
`w.equals(new Where("Dune", 3))`: another object with the same values, so `true`.

A record's values can never change after it is made, which makes records safe to share.
:::

:::step{type=example title="Worked example: a record with methods of its own"}
A record can have methods too. They go between its braces. Here is a shift at the library desk, from one full hour to
another. (Only to read; it is not in your project.)

```java
public record Shift(int start, int end) {
    public int hours() {
        return end - start;
    }

    public boolean startsBefore(Shift other) {
        return start < other.start();
    }
}
```

```java
Shift morning = new Shift(9, 13);
Shift evening = new Shift(14, 20);
System.out.println(morning.hours());                  // 4
System.out.println(evening.hours());                  // 6
System.out.println(morning.startsBefore(evening));    // true
```

1. There is no `static`, so each method works on one object. In `morning.hours()`, that object is `morning`, and inside the
   method `start` and `end` are **its** values: 13 - 9.
2. `startsBefore(Shift other)` takes a second shift. A plain `start` is still the value of the object you called the method
   on. For the other object, say whose value you mean, with its getter: `other.start()`.
3. So in `morning.startsBefore(evening)`, `start` is 9 and `other.start()` is 14.
:::

:::step{type=task task=point_distance title="Your turn: the distance between two points"}
Open `Point.java`: `Point` is a record with `x` and `y`. Make `distanceTo(other)` give back the straight-line distance
to another point, rounded to two decimals.

The distance is the square root of (dx squared + dy squared), where dx and dy are the differences in x and y:
`Math.sqrt(...)` and `Math.pow(d, 2)` (or just `d * d`) do the maths, and chapter 3's `Math.round(x * 100) / 100.0`
rounds.

`new Point(0, 0).distanceTo(new Point(3, 4))` gives `5.0`, and `new Point(1, 1).distanceTo(new Point(2, 2))` gives
`1.41`.

```bash run
cd /workspace/09-classes-and-objects && java Point.java
```

It prints `5.0` and `1.41` when you are done. Then press **Check**. The usual slip: `Math.round(d * 100) / 100` without
the `.0`. `Math.round` gives back a whole number, so that is integer division again (chapter 3), and 1.41 becomes `1.0`
(we tried it).
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What makes a method belong to each object rather than to the class?
:::
- [ ] The word `public` in front of it
- [ ] A `return` in its body
- [x] There is no `static` in front of it
:::explain
A `static` method belongs to the class itself. Without `static`, a method runs on one object and can use its fields.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Why make `balance` private?
:::
- [ ] So that nobody outside can ever read it
- [x] So that only methods with checks change it
- [ ] So that every account has the same balance
:::explain
A private field can still be read through a getter. What `private` blocks is a change from outside that no method has
checked.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `record Where(String title, int shelf)` give you for free?
:::
- [x] A constructor, getters, `toString` and `equals`
- [ ] A constructor, getters and setters, but no `toString`
- [ ] Only the two fields: you write the methods yourself
:::explain
The values of a record never change after it is made, so there is nothing to set. Everything else comes for free,
`hashCode` too.
:::
:::

:::step{type=deep-dive title="Go deeper: toString, equals and the null reference"}
**toString.** An object of a plain class prints like `Book@222114ba`, just as arrays did. Write your own `toString()` in
the class to give it a readable form, and `println(book)` uses it automatically. Records do this for you.

**equals and hashCode.** For a class, `a.equals(b)` is the same as `a == b` unless you write your own. If you do,
you must also write `hashCode`, or `HashMap` and `HashSet` break in strange ways: the capstone (chapter 19) has a bug
exactly like this for you to fix.

**null.** A reference variable can hold `null`: no object at all. Calling a method on it throws a
`NullPointerException`, the most famous exception in Java. We tried it with `Book book = null; book.borrow();`, and Java
said `NullPointerException: Cannot invoke "Book.borrow()" because "<local1>" is null`. (`<local1>` is a variable of the
method; Java does not always know its name while the program runs.) The inventor of the null reference, Tony Hoare,
later called it his "billion-dollar mistake".
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write a class with private fields, a constructor and instance methods, and create objects with `new`.
- Explain `this`, `static` versus instance methods, and references to objects.
- Protect an object's data with encapsulation: check, throw, and only then change.
- Use records for plain values, with their free constructor, getters, `toString`, `equals` and `hashCode`.

:::photo{src="/lesson-images/java/java-09-sketch.webp" alt="Sketchnote: Classes and objects. A class is a plan; each object made with new has its own fields, and guards them with its methods. Flow: new BankAccount for Asha, deposit(500), withdraw(1000), check first and refuse, balance unchanged. Remember: private fields change only through the class's methods; no static means the method works on one object; a variable holds a reference to an object; a record gives fields, getters, toString and equals." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 10: interfaces and inheritance, so different kinds of objects can be used the same way.
:::
