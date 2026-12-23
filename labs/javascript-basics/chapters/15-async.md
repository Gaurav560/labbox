:::step{type=story title="Which line prints first?"}
Here are four lines of JavaScript. Read them, and decide the order they print in:

```js
console.log("1. start");
setTimeout(() => console.log("2. timer, after 0 ms"), 0);
Promise.resolve().then(() => console.log("3. promise"));
console.log("4. end");
```

`setTimeout(f, ms)` asks JavaScript to run the function `f` after `ms` **milliseconds** (thousandths of a second).
`Promise.resolve().then(f)` asks it to run `f` once a promise, an already-finished one here, is ready; promises get
their own steps below. A timer of **zero** milliseconds should run straight away, surely? Run it in a minute and see.
The real order tells you exactly how JavaScript works underneath: one worker, a queue of jobs, and a strict rule about
who goes next.

Mixtape needs this. Downloading a song takes time, and a music app that froze every time it waited for the network
would be useless. Today you learn how JavaScript waits **without stopping**.

:::mission
Make `fetchAll` ask for every price at the same time, and make `retry` try a flaky task again until it works.
:::
:::

:::step{type=try title="The real order" file="15-async/order.js" line="2-5"}
Open `order.js` and run it:

```bash run
cd /workspace/15-async && node order.js
```

```text
1. start
4. end
3. promise
2. timer, after 0 ms
```

1, 4, 3, 2. Neither of the "later" lines interrupted the normal code: both waited until line 4 was done. And the
promise went **before** the timer, even though the timer was set first, with zero milliseconds. The diagram below
shows why.
:::

:::step{type=concept title="One worker and a queue"}
JavaScript runs on **one thread**: one worker that does one thing at a time. It never stops in the middle of your
code to run something else. Press Play:

:::diagram{name="js-event-loop"}
The call stack runs your code to the end; then all promise jobs run; then one timer job; and the loop goes round.
:::

So "later" in JavaScript means: "when the current code has finished, and it is my turn in the queue". A 0 ms timer
means "as soon as possible after that", not "now". And promise jobs always jump ahead of timers. This whole system is
called the **event loop**, and it is why one thread can serve thousands of downloads at once: while it waits for the
network, it is free to do other work. (Node itself keeps a few helper threads for slow jobs such as reading files,
but your JavaScript runs on the one.)
:::

:::step{type=concept title="A promise is a receipt"}
When you order at a busy food counter, you get a **receipt** straight away, and your food later. A **promise** is that
receipt: an object that stands for a value that is not ready yet.

```js
const p = download("Neon Lanes");          // a promise, at once
p.then((title) => console.log(title));     // runs later, when ready
```

A promise is **pending** at first, then either **fulfilled** (here is the value) or **rejected** (it failed, with an
error).

:::picture{name="token-receipt" concept="A promise is a receipt"}
The receipt is available immediately. Its final outcome arrives later.
:::
:::

:::step{type=concept title="async and await"}
`await` waits for a promise **without freezing everything else**, and gives you its value:

```js
async function playNext() {
  const title = await download("Neon Lanes");
  console.log("now playing", title);
}
```

- `await` works inside a function marked `async`. (There is one exception; Go deeper shows it.)
- An `async` function always gives back a promise, so whoever calls it awaits it too.
- If the promise is rejected, `await` **throws** its error, so chapter 14's `try`/`catch` works as usual. You will see
  that happen in a moment.

:::picture{name="parallel-tickets" concept="async and await"}
One suspended function can wait while other work keeps moving.
:::
:::

:::step{type=try title="Forgetting await" file="15-async/forgot.js" line="4-8"}
Open `forgot.js`:

```js
async function main() {
  const title = download("Neon Lanes");
  console.log(title);
  console.log(await download("Neon Lanes"));
}
```

```bash run
cd /workspace/15-async && node forgot.js
```

```text
Promise { <pending> }
Neon Lanes
```

Without `await`, you get the **receipt**, not the song: `Promise { <pending> }`. This is one of the most common async
bugs in JavaScript, and now you will recognise it on sight.

Line 2 of the file makes the pretend download that this chapter plays with:

```js
const download = (title) => new Promise((resolve) => setTimeout(() => resolve(title), 100));
```

`new Promise(...)` builds a promise by hand. JavaScript hands you a function, here called `resolve`; when you call it
with a value, the promise is fulfilled with that value. Here a timer does that after 100 ms. You will rarely write
such a line yourself: real functions that wait, such as `fetch`, which asks a server for something, give you a promise
already.
:::

:::step{type=try title="When the work fails" file="15-async/failing.js" line="2-27"}
Networks break, and songs are missing. What happens to a promise then? Open `failing.js`. Its `download` refuses an
empty title, the way you learned in chapter 14:

```js
async function download(title) {
  if (title === "") {
    throw new Error("no title to download");
  }
  return title;
}
```

An `async` function always gives back a promise. When it throws, that promise is **rejected**, and whoever waits for it
with `await` gets the error, right there. Two functions wait for the same failing download, one with a `try` and one
without:

```js
async function careful() {
  try {
    console.log("got", await download(""));
  } catch (error) {
    console.log("caught:", error.message);
  }
}

async function careless() {
  console.log("got", await download(""));
}
```

`main` calls `careful` first, then `careless`:

```bash run
cd /workspace/15-async && node failing.js
```

```text
caught: no title to download
/workspace/15-async/failing.js:4
    throw new Error("no title to download");
          ^

Error: no title to download
    at download (/workspace/15-async/failing.js:4:11)
    at careless (/workspace/15-async/failing.js:18:28)
    at main (/workspace/15-async/failing.js:23:9)
```

This program is meant to stop. In `careful`, `await` threw the error inside the `try`, `catch` dealt with it, and the
program went on. In `careless` nobody caught it, and nobody in `main` either, so it ended the program, like every
uncaught error; `all done`, the last line of `main`, was never printed. Read the stack trace from the top: `download`
threw, `careless` was waiting for it, and `main` was waiting for `careless`.

A promise that you build by hand can fail too. JavaScript hands you a second function for that, usually called `reject`.
This download always fails after 100 ms:

```js
const download = (title) =>
  new Promise((resolve, reject) => setTimeout(() => reject(new Error("no network")), 100));
```

`await download("Neon Lanes")` then throws `Error: no network` (we tried it).
:::

:::step{type=try title="One at a time, or all at once?" file="15-async/download.js" line="4-29"}
Open `download.js`. Three downloads of 300 ms each, done two ways:

```bash run
cd /workspace/15-async && node download.js
```

```text
[ 'Monsoon Drive', 'Neon Lanes', 'Slow Sunday' ]
true true
```

`oneByOne` awaits each download before starting the next: at least 900 ms. `allAtOnce` starts all three first, then
waits once with `Promise.all`: under 450 ms, about as long as the slowest one. We timed both on the lab machine: 901
ms and 303 ms. The file prints `true true` rather than the times because times wobble a little from run to run. And
`Promise.all` gives back the values **in the order you asked**, whichever finished first.
:::

:::step{type=example title="Worked example: two prices at once"}
```js
async function priceOfTwo() {
  const jellyP = fetchPrice("jelly");
  const bunP = fetchPrice("bun");
  const [jelly, bun] = await Promise.all([jellyP, bunP]);
  return jelly + bun;
}
```

1. Calling without `await` **starts** the work and gives promises straight away.
2. `Promise.all` waits for all of them and gives the values in the same order. `const [jelly, bun]` takes the two apart
   (chapter 10).

With 100 ms each, this takes about 100 ms instead of 200. Think of **one** cook with three pots on the stove. The pots
all boil at the same time, and the cook only comes back when one of them is ready. JavaScript is that one cook, and
the pots are the servers and timers it waits for.

So `Promise.all` saves **waiting**, not calculating. When your own code has a lot to work out, there is still one worker
to do it. We gave it three long calculations, four times each way: one after the other they took 1.6 to 1.9 seconds, and
with `Promise.all` 1.5 to 1.8 seconds. That is no gain worth speaking of.
:::

:::step{type=task task=fetch_all title="Your turn: fetch every price at once"}
Open `prices.js`. `fetchAll(items, fetchPrice)` works, but waits for one price before asking for the next. Make it start
every fetch at once, and still give back the prices **in the items' order**.

The worked example started two prices, each by its own name. Here the list can have any length, so start one fetch for
**each item**, and collect the promises in an array.

```bash run
cd /workspace/15-async && node prices.js
```

The first line shows the prices and the time they took: `[ 30, 15, 20 ] after 301 ms` before your change, and about
100 ms after it (we saw 101). Each price is the length of the item's name times 5, a stand-in for a real price list. The
two lines below it belong to the next task. Then press **Check**: it measures how many fetches run at the same time.

The usual slips, each one tried on a lab machine:

- Starting every fetch, but giving back the promises themselves: that is an array of receipts,
  `[ Promise { <pending> }, ... ] after 0 ms`, not prices. The check says exactly that.
- `items.map(item => await fetchPrice(item))`: `await` inside an arrow that is not `async`. Node refuses the whole
  file with a confusing message, `SyntaxError: missing ) after argument list`, pointing at the `await`. You do not need
  an `await` in there at all: start first, and wait once, for all of them together.
:::

:::step{type=concept title="Retrying a flaky task"}
Networks fail now and then. A common fix is to **try again** a few times before giving up:

```js
for (let i = 0; i < 3; i++) {
  try {
    return await sendMessage();
  } catch (error) {
    console.log(`try ${i + 1} failed: ${error.message}`);
  }
}
```

`return` inside the loop ends the whole function as soon as one try works. If every try fails, the loop simply ends:
decide what to do then.

Why `return await`, and not just `return`? `await` waits **inside** the `try`, so a failure is thrown there, and `catch`
sees it. With `return sendMessage();`, the function hands its caller the promise and is finished at once. The failure
comes later, when the `try` is long over: `catch` never runs, and nothing is tried again (we tried it).

Real programs often wait a moment before the next try, and a little longer after each failure, so that a busy server
gets time to recover. That is called **backoff**. Your task works without it.

:::picture{name="retry-stamps" concept="Retrying a flaky task"}
Each failure opens another attempt while tries remain. A success ends the journey.
:::
:::

:::step{type=predict title="Guess first"}
:::question
What does `console.log("a"); setTimeout(() => console.log("b"), 0); console.log("c");` print?
:::
- [ ] `a b c`
- [ ] `b a c`
- [x] `a c b`
:::explain
The timer's job waits in the queue until the current code (which prints a and c) has finished.
:::
:::

:::step{type=task task=retry title="Your turn: try again"}
In `prices.js`, make `retry(task, times)` call the async `task` up to `times` times: give back the first success, or,
when every try fails, **throw the last error**.

With a task that fails twice and then works, `retry(task, 5)` gives its value on the third try. A task that always
fails, with `times` of 2, is tried exactly twice.

```bash run
cd /workspace/15-async && node prices.js
```

The last two lines of the output show your `retry` at work. The function `tryRetry`, near the end of the file, gives
it a task that fails a few times before it works, and prints how that ended. Before you start, the first failure ends
it both times:

```text
2 failures, up to 5 tries: threw "call 1 failed" after call 1
9 failures, up to 2 tries: threw "call 1 failed" after call 1
```

When your function works, they are:

```text
2 failures, up to 5 tries: gave "ok" after call 3
9 failures, up to 2 tries: threw "call 2 failed" after call 2
```

You can try more: write a line of your own into `main`, such as `await tryRetry(0, 3);`. In `main`, `await` works, and
Check skips that part of the file. Outside a function, an `await` stops the whole file with `ReferenceError: require is
not defined`; Go deeper says why. Then press **Check**.

The usual slips, each one tried with the real check:

- `return task();` without `await`: the two lines stay as they were before you started, because the failure comes when
  the `try` is over.
- Catching every failure and never throwing: when all tries fail, the loop ends and the function gives back
  `undefined`, and the last line says `gave "undefined" after call 2`. After the loop you still need the last error, and
  the `error` of a `catch` block exists only inside that block (chapter 5): remember it somewhere that lives longer.
- `i <= times`: one try too many. The last line ends with `after call 3`, and the check says `retry(task, 2) tried 3
  times; it should try exactly 2`.
:::

:::step{type=predict title="Quick check (1 of 3)"}
:::question
`const t = download("x");` without `await`. What is `t`?
:::
- [ ] The title
- [x] A promise
- [ ] `undefined`
:::explain
Without `await` you hold the receipt, not the value.
:::
:::

:::step{type=predict title="Quick check (2 of 3)"}
:::question
Which runs first: the `then` of a promise that is already fulfilled, or a 0 ms timer that was set before it?
:::
- [x] The promise's `then`
- [ ] The timer, because it was set first
- [ ] It changes from run to run
:::explain
Promise jobs always run before the next timer job, so the order is the same on every run.
:::
:::

:::step{type=predict title="Quick check (3 of 3)"}
:::question
In what order does `Promise.all` give back its values?
:::
- [ ] The order they finished
- [ ] An order that changes from run to run
- [x] The order they were given
:::explain
`Promise.all` keeps your order, so each value lines up with what you asked for.
:::
:::

:::step{type=deep-dive title="Go deeper: .catch, Promise.allSettled, any, race, and top-level await"}
**.catch.** Next to `then`, every promise has a method for failures: `download("").catch((error) =>
console.log(error.message))` runs the function when the promise is rejected (we tried it). You will meet it in older
code. A `try` with an `await` in it does the same job, and reads like ordinary code.

**allSettled.** `Promise.all` fails as soon as one promise fails. `Promise.allSettled` waits for every one and tells
you which worked and which did not.

**race and any.** `Promise.race` gives the first to finish, success or failure (handy for timeouts); `Promise.any` the
first success.

**Top-level await.** In ES modules (chapter 13), `await` works at the top of a file too, outside any function. In a
file that uses `require` it does not. Node sees the `await` and takes the whole file for an ES module, where there is
no `require`, so it stops with `ReferenceError: require is not defined` (we tried it). An `async` function around your
code, like `main` in `forgot.js`, works in every file.

**Callbacks.** Before promises came into the language (2015), async code passed functions to call later:
`readFile(path, (error, text) => { ... })`. Nest a few, and you get the famous "callback pyramid". Promises and
`await` were invented to flatten it.
:::

:::step{type=recap title="What you can do now"}
You can now:

- Explain the event loop: one worker, your code first, then promise jobs, then timers.
- Use promises, `async` and `await`, and spot a forgotten `await` by its `Promise { <pending> }`.
- Catch the failure of a promise with `await` inside a `try`, and read the stack trace when nobody caught it.
- Wait for many things at once with `Promise.all`, getting results in your order.
- Retry a flaky task with `await` inside `try`/`catch` in a loop.

:::photo{src="/lesson-images/javascript/js-15-sketch.webp" alt="Sketchnote: Async, promises and await. JavaScript runs on one worker; it finishes the current code, then runs promise jobs, then the next timer: the event loop. Flow: start the work, get a promise at once, do other things, await gives the value, or throws its error. Remember: await only works inside an async function; forgot await, you hold a pending Promise; start them all, then await Promise.all, results in your order; a 0 ms timer still waits for the current code." ai="true"}
One page of notes for this chapter. Its first rule has the one exception that Go deeper shows: in an ES module, `await`
also works outside a function.
:::

Next, chapter 17: files and a command-line program, so Mixtape can read real playlists from disk.
:::
