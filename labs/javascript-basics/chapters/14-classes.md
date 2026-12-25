:::step{type=story title="What is this?"}
Mixtape has hundreds of songs, and every one needs the same things: a title, a length, a count of plays, a way to be
played. Writing an object by hand for each would be madness. A **class** is a blueprint: write it once, and build as
many songs from it as you like, each with its own data.

Classes bring one strange little word with them: `this`. Inside a song, `this` means "the song I am". Simple, until
you hand a song's method to someone else, and `this` suddenly means nothing at all. It is one of JavaScript's most
famous surprises, and you will make it happen on purpose today.

:::mission
Finish a `BankAccount` that refuses bad amounts, then give `Circle` an `area()` so `totalArea` can add up any mix of
shapes.
:::
:::

:::step{type=concept title="A class is a blueprint"}
A class describes what every object of its kind has and can do:

```js
class Song {
  constructor(title, seconds) {
    this.title = title;
    this.seconds = seconds;
  }
}

const a = new Song("Neon Lanes", 198);
```

- `constructor` runs once for each new object; `this` is the brand-new object being built.
- `new Song(...)` makes an object from the blueprint. Its `title` and `seconds` are its own.
- A function that belongs to a class, like `play()` below, is called a **method**, the same word as chapter 7's
  string methods: a function that belongs to a value, called with a dot. Inside a class it is written without the word
  `function`.

:::picture{name="blueprint-houses" concept="A class is a blueprint"}
One blueprint, many houses, each with its own furniture.
:::
:::

:::step{type=try title="Two songs, two play counts" file="14-classes/song.js" line="2-26"}
Open `song.js`. The class also has a method, a **private** field and a getter:

```js
class Song {
  #plays = 0;

  play() {
    this.#plays = this.#plays + 1;
    return `${this.title}: play number ${this.#plays}`;
  }

  get plays() {
    return this.#plays;
  }
}
```

```bash run
cd /workspace/14-classes && node song.js
```

```text
Neon Lanes: play number 1
Neon Lanes: play number 2
Slow Sunday: play number 1
2 1 Neon Lanes
undefined function
```

Each song counts its own plays: two for Neon Lanes, one for Slow Sunday. `#plays` starts with `#`, which makes it
**private**: only code inside the class can touch it, so nobody can set a song's plays to -40. A **getter** is a
method written with `get` in front: the outside reads `a.plays` with no brackets, as if it were a property, and the
method runs. There is no matching way to **set** it, so `#plays` can only change through `play()`. `a.secret` was
never set, so it is `undefined`. And the last line: `typeof Song` is `"function"`. Underneath, a class is a special
kind of function.
:::

:::step{type=concept title="Methods, and a private balance"}
Private fields are how an object **protects itself**. A bank account keeps its balance private and offers only two
ways to change it, both of which check the amount first:

```js
class BankAccount {
  #balance = 0;

  get balance() {
    return this.#balance;
  }

  deposit(amount) {
    // check, then change #balance
  }
}
```

From outside, `account.#balance = 1000000` is a SyntaxError before anything runs: `SyntaxError: Private field
'#balance' must be declared in an enclosing class` (we tried it with a small class). The only door is `deposit`, and
`deposit` decides who gets in.

:::picture{name="bank-counter" concept="Methods, and a private balance"}
You cannot reach into the vault; the clerk at the counter checks every request.
:::
:::

:::step{type=example title="Worked example: a volume knob that refuses nonsense"}
```js
class Volume {
  #level = 5;

  get level() {
    return this.#level;
  }

  set(level) {
    if (!Number.isInteger(level) || level < 0 || level > 10) {
      throw new RangeError(`volume must be 0 to 10, not ${level}`);
    }
    this.#level = level;
  }
}
```

1. The level is private, readable through a getter.
2. `set` checks **first** and throws (chapter 14) when the value is bad.
3. Only then does it change the field, so a refused call leaves the volume exactly as it was.

Your `BankAccount` protects its balance in the same way, with two doors instead of one.
:::

:::step{type=task task=bank_account title="Your turn: an account that refuses bad amounts"}
Open `bank.js` and finish `deposit` and `withdraw`:

- `deposit(amount)` adds the amount; zero or a negative amount throws a **RangeError**.
- `withdraw(amount)` takes it out; a zero or negative amount, or more than the balance, throws a **RangeError** and
  leaves the balance as it was. Taking out the whole balance is fine: it leaves `0`.
- Amounts can have paise, such as `99.5`, and a deposit has no upper limit.
- `#balance` stays private, as it is in the file. Every account has its own, and only these two methods change it.

After `deposit(500)` and `withdraw(200)`, `balance` is `300`.

```bash run
cd /workspace/14-classes && node bank.js
```

The file pays in 500, takes out 200, and then tries two amounts that your account should refuse. Before you start it
prints `Riya 0`, and says that both bad amounts `went through`: the empty methods do nothing yet. When yours work, the
first four lines are these (we ran them):

```text
Riya 300
deposit(-5) was refused: RangeError
withdraw(1000) was refused: RangeError
balance now 300
```

The last line, `0`, belongs to the next task. Then press **Check**.

The usual slips, each one tried on a lab machine:

- `throw new Error(...)` instead of `throw new RangeError(...)`: the check says `deposit(0) should throw a
  RangeError, not an Error`. The kind of error is part of the answer.
- Changing the balance first and checking it after. The error is thrown, but too late: both amounts are refused, and
  still the fourth line says `balance now -700`. Check first, as the volume knob did.
- Forgetting `this.`: with `balance = balance + amount;` the program stops with `ReferenceError: balance is not defined`.
  A method cannot see the data of its object just by its name. It has to say whose data it means: `this.#balance`.
- Writing to the getter: `this.balance = ...` stops with `TypeError: Cannot set property balance of #<BankAccount> which has
  only a getter`. A getter only reads. The methods change `#balance` itself.
:::

:::step{type=try title="The method that forgot its object" file="14-classes/lostthis.js" line="13-22"}
Now the famous surprise. Open `lostthis.js`:

```js
const p = new Player("Mixtape");
console.log(p.hello());

const later = p.hello;
console.log(later());
```

```bash run
cd /workspace/14-classes && node lostthis.js
```

```text
Mixtape says hello
TypeError: Cannot read properties of undefined (reading 'name')
Mixtape says hello
```

`p.hello()` worked. But `const later = p.hello` copied **just the function**, without its object. In JavaScript,
`this` is decided by **how a function is called**, not where it was written: `p.hello()` has `p` before the dot, so
`this` is `p`. `later()` has nothing before the dot, so `this` is `undefined`, and `undefined.name` crashes. (The file
wraps that call in `try`/`catch`, chapter 14, so the crash is printed as one line and the program goes on.) Code
inside a class always follows strict mode (chapter 12), which is why `this` is `undefined` here rather than something
stranger.

This bites when you pass a method to something else, like a timer or a button. The fix on the last line,
`p.hello.bind(p)`, makes a copy of the function with `this` tied to `p` forever. (An arrow function
`() => p.hello()` works too.)
:::

:::step{type=predict title="Guess first"}
:::question
`a` and `b` are two `new BankAccount("Riya")`. After `a.deposit(500)`, what is `b.balance`?
:::
- [x] `0`
- [ ] `500`
- [ ] `undefined`
:::explain
Each `new` makes a separate object, with its own private balance.
:::
:::

:::step{type=concept title="Same method name, different classes"}
Different classes can offer a method with the **same name**, each doing its own version:

```js
class Square {
  constructor(side) { this.side = side; }
  area() { return this.side ** 2; }
}

for (const s of [new Square(2), new Rect(3, 4)]) {
  console.log(s.area());   // 4, then 12
}
```

`**` means "to the power of": `2 ** 2` is 4, `2 ** 3` is 8. The loop never asks which shape it has: it just calls
`area()`. Like a wall socket, anything with the right plug fits. That idea is called **polymorphism**.

:::picture{name="plug-socket" code='area()' concept="Same method name, different classes"}
Anything with the right plug fits the socket.
:::
:::

:::step{type=task task=total_area title="Your turn: circles, and the total area"}
In `bank.js`, give `Circle` an `area()` method (`Math.PI` times the radius squared), and make `totalArea(shapes)` add up
every shape's area and round the total to 2 decimals: once, at the end.

`totalArea([new Rect(3, 4), new Circle(1)])` gives `15.14`, and `totalArea([])` gives `0`.

```bash run
cd /workspace/14-classes && node bank.js
```

The last line shows the first example: `0` before you start, `15.14` when it works. Then press **Check**. It also brings a
shape that your file does not know, with an `area()` of its own: `totalArea` asks every shape for its area, whatever it is.

The usual slips, each one tried on a lab machine:

- Rounding with `toFixed(2)`. It gives the text `"15.14"`, not the number (chapter 3's trap again, and `Math.round` is the
  way out).
- `Math.PI` times the radius times 2. That is the distance **around** the circle, not its area, and makes the total
  `18.28`. "Squared" means the radius times itself.
- Rounding every single area before adding. Four circles with radius 1 then give `12.56`, and `12.57` is right.
:::

:::step{type=try title="A podcast is a kind of track" file="14-classes/podcast.js" line="2-30"}
One more tool. Open `podcast.js`. A `Track` has a title, a length in seconds and two methods. A `Podcast` **extends**
`Track`: it gets everything a track has, adds a host, and writes only what is different:

```js
class Track {
  // the constructor keeps title and seconds, like the one of Song

  label() {
    return `${this.title} ${this.length()}`;
  }

  length() {
    return `${Math.floor(this.seconds / 60)} min`;
  }
}

class Podcast extends Track {
  constructor(title, seconds, host) {
    super(title, seconds);
    this.host = host;
  }

  length() {
    return `${Math.round(this.seconds / 60)} min episode`;
  }
}
```

```bash run
cd /workspace/14-classes && node podcast.js
```

```text
Neon Lanes 3 min
Night Shift 46 min episode
true
```

`super(title, seconds)` runs the constructor of the parent, `Track`. It has to come before the first `this`: the parent
starts the new object, and the child adds to it. (Turn the two lines round, and Node stops with `ReferenceError: Must call
super constructor in derived class before accessing 'this' or returning from derived constructor`; we tried it.)

`label()` was written once, in `Track`, but for the podcast it called the **podcast's** `length()`: the object decides
which version runs, polymorphism again. And a podcast is `instanceof Track`, because it is one.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
What makes a field private in a JavaScript class?
:::
- [ ] The word `private` in front of it
- [ ] An underscore `_` at the start of its name
- [x] A `#` at the start of its name
:::explain
`#balance` can only be used inside the class. Outside, even reading it is a SyntaxError. A name like `_balance` is
only a polite request: any code can still read and change it. And JavaScript has no `private` keyword (TypeScript has
one).
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
`play` is a method of the class `Song`. `const f = song.play; f();` What is `this` inside `play` now?
:::
- [ ] `song`
- [x] `undefined`
- [ ] The class `Song`
:::explain
`this` comes from the call: `f()` has nothing before the dot. Use `song.play.bind(song)` to keep it.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
What does `super(title, seconds)` do inside a child class's constructor?
:::
- [x] Runs the parent class's constructor
- [ ] Copies the parent's methods into the child
- [ ] Makes a second object of the parent class
:::explain
The parent sets up its part of the new object first; then the child adds its own. It stays one object, and the parent's
methods are not copied: JavaScript finds them through a link to the parent.
:::
:::

:::step{type=deep-dive title="Go deeper: prototypes, static and arrow methods" file="14-classes/prototype.js" line="14-22"}
**Prototypes: where the methods live.** An object made from a class holds only its own data. So where does it find its
methods? Open `prototype.js`. A `Podcast` extends a `Track` again, and only `Track` has a `label()`. The program calls it,
and then looks for the place where it was found:

```js
const episode = new Podcast("Night Shift");
console.log(episode.label());
console.log("in the object itself:", Object.keys(episode));

let place = Object.getPrototypeOf(episode);
while (place !== null) {
  console.log(place.constructor.name, "has label:", Object.hasOwn(place, "label"));
  place = Object.getPrototypeOf(place);
}
```

```bash run
cd /workspace/14-classes && node prototype.js
```

```text
Now playing: Night Shift
in the object itself: [ 'title' ]
Podcast has label: false
Track has label: true
Object has label: false
```

`episode.label()` works, although the object itself holds nothing but `title`. The methods of a class stand **once**,
in an object of their own, the class's **prototype**, and every object has a hidden link to it. JavaScript looks for a
name in the object first. If it is not there, it follows the link to the prototype, and then the prototype's own link,
until it finds the name. At the end of the chain, the answer is `undefined`. The loop in the file walks along this
chain: from `Podcast`, which `extends` has linked to `Track`, up to `Object`, the end of nearly every chain. That is
where the built-in names in a plain `{}` come from, the trap of chapter 10.

Before 2015, JavaScript had no `class`. People wrote a function, and put the methods on its prototype by hand:

```js
function Song(title) {
  this.title = title;
}

Song.prototype.label = function () {
  return `Now playing: ${this.title}`;
};
```

`new Song("Neon Lanes").label()` works just the same (we ran it). `class` is a friendlier way to write exactly this.
In older code you will still meet the old way, and now you can read it.

**static.** `static fromJSON(text) { ... }` belongs to the class itself: `Song.fromJSON(text)`, not `a.fromJSON`.

**Arrow methods.** `` hello = () => `${this.name} says hello`; `` written as a field keeps `this` forever, because arrow
functions take `this` from where they were written. You will meet them in code that hands its methods on, to timers or
buttons.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Write a class with a constructor, methods, private `#` fields and getters, and build objects with `new`.
- Protect an object's data: check first, throw on bad input, only then change.
- Explain why `this` gets lost when a method is passed around, and fix it with `bind` or an arrow.
- Use the same method name across classes, and share code with `extends` and `super`.

:::photo{src="/lesson-images/javascript/js-14-sketch.webp" alt="Sketchnote: Classes. A class is a blueprint; new builds an object from it, the constructor fills in that object's own data. Flow: class with a constructor, new makes an object, methods use this, private hash fields protect it, extends shares the rest. Remember: check first, then change, a refused call leaves the data as it was; this depends on how a method is called; bind or an arrow keeps this when you pass a method on; the same method name in different classes is polymorphism." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 16: promises, async and await, and the order in which JavaScript really runs your code.
:::
