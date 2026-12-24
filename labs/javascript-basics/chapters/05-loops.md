:::step{type=story title="How do you play a thousand songs without writing a thousand lines?"}
Mixtape has three songs today. Next week it might have three hundred. You cannot write a `console.log` for each one:
you do not even know how many there will be.

A **loop** runs the same lines again and again, once for each song, or until a job is done. With a loop, three lines
of code handle three songs or three million. Today you meet the two loops you will use every single day, and two more
for the days when nobody can count the laps beforehand.

:::mission
Write `sumTo`, which adds up 1 to n, and `countVowels`, which counts the vowels in a song title.
:::
:::

:::step{type=try title="A running total, song by song" file="05-loops/queue.js" line="2-9"}
Open `queue.js`:

```js
const titles = ["Monsoon Drive", "Neon Lanes", "Slow Sunday"];
const seconds = [245, 198, 312];

let total = 0;
for (let i = 0; i < seconds.length; i++) {
  total = total + seconds[i];
  console.log(`${titles[i]}: ${total} seconds so far`);
}
```

```bash run
cd /workspace/05-loops && node queue.js
```

```text
Monsoon Drive: 245 seconds so far
Neon Lanes: 443 seconds so far
Slow Sunday: 755 seconds so far
Up next: Monsoon Drive
Up next: Neon Lanes
Up next: Slow Sunday
```

Two small things from chapter 8 appear early here. `["Monsoon Drive", ...]` is a **list** (JavaScript calls it an
array): values in square brackets, each in a numbered position starting at 0. `seconds[i]` is the item at position
`i`, and `seconds.length` is how many items there are, 3.

Three songs, one block of code, run three times. `total` grew each time round: 245, then 443, then 755. That pattern,
start at 0 and add inside the loop, adds up prices, marks and minutes everywhere. (The three "Up next" lines come from
a second loop at the bottom of the file; it gets its own step below.)
:::

:::step{type=concept title="Repeating with a counter"}
The `for` loop has three parts, separated by `;`:

```js
for (let i = 0; i < seconds.length; i++) {
  // runs once for each i
}
```

1. `let i = 0` runs once, at the start: positions begin at 0.
2. `i < seconds.length` is checked **before every lap**; when it is false, the loop ends.
3. `i++` (add 1 to `i`) runs **after every lap**.

`let i` is used instead of `const i` because `i` changes on every lap; a `const` could not be added to.

So `i` is 0, 1, 2, and then 3 fails the check. Three laps for three songs.

:::picture{name="running-track" concept="Repeating with a counter"}
The counter marks each lap until the runner reaches the finish line.
:::
:::

:::step{type=concept title="for...of: each item, no counter" file="05-loops/queue.js" line="11-13"}
When you do not need the position, there is a simpler loop:

```js
for (const title of titles) {
  console.log("Up next:", title);
}
```

`for...of` hands you **each item in turn**: no counter, no `.length`. The last three lines of the output above come
from this loop. Use it whenever you only need the items, because there is little to get wrong. With a counter there is
more: a loop with `i <= titles.length` goes one lap too far and prints `undefined`, and one that starts with `let i = 1`
leaves out the first title, which stands at position 0 (we tried both).

Why is `title` a `const`, when it holds another song in every lap? Because every lap makes a new `title`. Nothing changes
it during the lap.

Only mind the little word: it is `of`, not `in`. `for (const title in titles)` is JavaScript too, but it hands you the
positions. It prints `0`, `1` and `2`, and no error (we tried it).

:::picture{name="postman" concept="for...of: each item, no counter"}
The postman visits every house in the street, one after another.
:::
:::

:::step{type=example title="Worked example: count the passing marks"}
```js
function countPassing(marks) {
  let count = 0;
  for (const mark of marks) {
    if (mark >= 40) {
      count = count + 1;
    }
  }
  return count;
}

countPassing([72, 35, 40, 90])   // 3
```

Adding to a variable is so common that it has a short form: `count += 1` means `count = count + 1`, and `count++` does
the same when you add exactly 1.

:::trace{title="countPassing([72, 35, 40, 90])"}
| mark | mark >= 40? | count |
|---|---|---|
| 72 | yes | 1 |
| 35 | no | 1 |
| 40 | yes | 2 |
| 90 | yes | 3 |
:::

1. Start the counter at 0, before the loop.
2. Inside the loop, decide (chapter 4) and add one when it fits.
3. Return the counter **after** the loop, once every item has been looked at.
:::

:::step{type=task task=sum_to title="Your turn: add up 1 to n"}
Open `loops.js` and make `sumTo(n)` give back 1 + 2 + ... + n. When `n` is 0 or less, give back `0`.

`sumTo(5)` gives `15`, `sumTo(100)` gives `5050`, and `sumTo(0)` gives `0`.

```bash run
cd /workspace/05-loops && node loops.js
```

Before you start, it prints `0 0 0` twice: the placeholders. The first line is `sumTo`, and when your function works it
is `15 5050 0`. The second line is for the next task. Then press **Check**.

The usual slips, each one tried on a lab machine:

- `i < n` instead of `i <= n`: the loop stops one lap early, and `sumTo(5)` gives `10` (1 + 2 + 3 + 4).
- Setting the total to 0 **inside** the loop (`total = 0;` as the loop's first line): it is reset on every lap, so
  `sumTo(5)` gives `5`, only the last number.
- Creating it inside the loop, `let total = 0;` within the `{ }`: then `return total` after the loop fails with
  `ReferenceError: total is not defined`. A `let` made inside a block exists only inside that block.

A curious fact: a boy called Carl Friedrich Gauss is said to have added 1 to 100 in his head at school, by pairing
1 + 100, 2 + 99 and so on: 50 pairs of 101 is 5050. Your loop does it the long way, and gets the same answer.
:::

:::step{type=concept title="while: when nobody knows the number of laps" file="05-loops/while.js" line="3-9"}
A `for` loop is right when you can count the laps: one for each song, or 1 to n. Sometimes nobody knows the number
beforehand. Mixtape has 100 listeners, and every month their number doubles. After how many months are there 5,000? A
**`while`** loop repeats its block as long as its condition is `true`. Open `while.js`. The first half answers the
question:

```js
let listeners = 100;
let months = 0;
while (listeners < 5000) {
  listeners = listeners * 2;
  months++;
}
console.log(`${listeners} listeners after ${months} months`);
```

```bash run
cd /workspace/05-loops && node while.js
```

```text
6400 listeners after 6 months
Playing Monsoon Drive
Playing Neon Lanes
Good night
```

JavaScript looks at the condition **before** every lap: are there still fewer than 5,000? While the answer is yes, the
block runs once more. You did not have to know the 6. The loop found it:

:::trace{title="100 listeners, doubled every month"}
| listeners | listeners < 5000? | listeners after the lap | months |
|---|---|---|---|
| 100 | yes | 200 | 1 |
| 200 | yes | 400 | 2 |
| 400 | yes | 800 | 3 |
| 800 | yes | 1600 | 4 |
| 1600 | yes | 3200 | 5 |
| 3200 | yes | 6400 | 6 |
| 6400 | no, the loop ends | 6400 | 6 |
:::

**do...while** turns the order round: first the block, then the question. The second half of the file is a sleep
timer. The listener sets it to 400 seconds, and Mixtape looks at it only **between** two songs, because it never cuts
a song off:

```js
do {
  console.log("Playing", titles[i]);
  timer = timer - seconds[i];
  i++;
} while (timer > 0 && i < titles.length);
```

After Monsoon Drive, 155 seconds are left, so Neon Lanes starts too. After that the timer is below 0, and the music
stops. Now change `let timer = 400;` to `let timer = 0;` and run the file again: Monsoon Drive still plays, because
the question comes after the lap. A plain `while` with the same condition would play nothing at all (we tried both).

**The loop that never ends.** Something in the block has to change the condition. Take out the line
`listeners = listeners * 2;`, and `listeners` stays 100 for ever: the program prints nothing and never comes back. Press
**Ctrl + C** in the terminal to stop it. Every programmer does this at least once.
:::

:::step{type=concept title="Looking at text one character at a time"}
Text is a row of characters, and `for...of` walks through it too:

```js
for (const ch of "Neon") {
  console.log(ch);   // N, then e, then o, then n
}
```

To treat capitals and small letters the same, change the whole text first: `"Neon".toLowerCase()` is `"neon"`. And
`"aeiou".includes(ch)` asks whether one character is a vowel.

:::picture{name="case-lenses" concept="Looking at text one character at a time"}
Look at each letter through the same lens, so A and a count the same.
:::
:::

:::step{type=task task=count_vowels title="Your turn: count the vowels"}
In `loops.js`, make `countVowels(text)` count the vowels (a, e, i, o, u), small letters and capitals alike.

`countVowels("Hello World")` gives `3`, `countVowels("AEIOU")` gives `5`, and `countVowels("rhythm")` gives `0`.

```bash run
cd /workspace/05-loops && node loops.js
```

Then press **Check**.

The usual slips, each one tried on a lab machine:

- Forgetting `toLowerCase()`. `"Hello World"` still gives `3`, because its vowels are all small, so it looks finished; but
  `"AEIOU"` gives `0`, and the second line reads `3 0 0` instead of `3 5 0`. That is why the check tries capitals too.
- `if (ch === "a" || "e" || "i" || "o" || "u")`. Now every character counts, and the line reads `11 5 6`. It is the trap of
  chapter 4: each side of `||` needs a whole question of its own. `includes` asks about all five letters at once.
:::

:::step{type=concept title="continue and break: leave a lap, or leave the loop" file="05-loops/skip.js" line="6-17"}
Sometimes one item must not go through the whole block. And sometimes you have seen enough, and the rest does not
matter. Mixtape fills a mix of at most 600 seconds, song by song. The file of Neon Lanes is broken: its length is 0.
Open `skip.js`:

```js
for (let i = 0; i < titles.length; i++) {
  if (seconds[i] === 0) {
    console.log("Skipping", titles[i]);
    continue;
  }
  if (total + seconds[i] > 600) {
    console.log("No room for", titles[i]);
    break;
  }
  total = total + seconds[i];
  console.log("Adding", titles[i]);
}
```

```bash run
cd /workspace/05-loops && node skip.js
```

```text
Adding Monsoon Drive
Skipping Neon Lanes
Adding Slow Sunday
No room for Paper Boats
557 seconds in the mix
```

- **`continue`** ends only **this lap**. The rest of the block is skipped, `i++` runs, and the loop goes on with the
  next song. Neon Lanes is not added, and Slow Sunday gets its turn.
- **`break`** ends **the whole loop**, at once. After Paper Boats, no other song is looked at.

There is a fifth song in the list, Rain Intro. It is only 40 seconds long, and it would still fit, but `break` ended
the loop before its turn. Change `break;` to `continue;` and run the file again. Now Rain Intro is in, and the last
line says `597 seconds in the mix`. Which one is right? That depends on what the mix should do, so ask yourself each
time: is it only this item, or is the work finished?

Both words work in every loop, `while` and `for...of` too. Chapter 17 reads a messy file with `continue`: a broken
line is skipped, and the next one gets its turn.
:::

:::step{type=concept title="A loop inside a loop" file="05-loops/chart.js" line="5-11"}
Mixtape draws a small chart of your week: one row for each day, one `#` for each song. There are several days, and
each day has several songs. So a loop goes inside a loop. Open `chart.js`:

```js
for (let d = 0; d < days.length; d++) {
  let row = days[d] + " ";
  for (let s = 0; s < songs[d]; s++) {
    row = row + "#";
  }
  console.log(row);
}
```

```bash run
cd /workspace/05-loops && node chart.js
```

```text
Mon ####
Tue ##
Wed ######
```

The inner loop does **all** its laps in **every single lap** of the outer loop. (`row + "#"` joins two texts, chapter
3's `+`.) Step through the first two days:

:::trace{title="Monday and Tuesday in chart.js"}
| d | s | row | note |
|---|---|---|---|
| 0 |  | Mon | The outer loop starts its first lap and makes a row. |
| 0 | 0 | Mon # | The inner loop starts at 0. |
| 0 | 1 | Mon ## | Its second lap. d is still 0. |
| 0 | 2 | Mon ### | Its third lap. |
| 0 | 3 | Mon #### | Its last lap: Monday has 4 songs. Then the row is printed. |
| 1 |  | Tue | The outer loop goes on, and makes a new row. |
| 1 | 0 | Tue # | The inner loop starts at 0 again. |
| 1 | 1 | Tue ## | Tuesday has only 2 songs, so this lap is the last one. |
:::

Look where `row` is made: inside the outer loop, so each day gets a new one, and before the inner loop, so it lasts
through all the inner laps. A `break` in the inner loop leaves only the inner loop. The outer one goes on with the
next day.

The laps **multiply**. To find songs that are in a playlist twice, you could compare every song with every other one:
for 10 songs that is about 100 laps, for 10,000 songs about 100 million. Chapter 10's Set does the same job with one
lap for each song.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`for (let i = 2; i <= 6; i = i + 2) { total = total + i; }` starts with `total = 0`. What is `total` after the loop?
:::
- [ ] `6`
- [x] `12`
- [ ] `20`
:::explain
The third part, `i = i + 2`, adds 2 after every lap, and `<=` includes the 6. So `i` is 2, 4 and 6, and the total is
2 + 4 + 6 = 12. At 8 the check fails.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A loop goes through ten songs. In the lap of the fourth song it reaches `continue`. What happens next?
:::
- [ ] The loop ends, and the program goes on below it
- [ ] The fourth song gets another lap
- [x] The loop goes on with the fifth song
:::explain
`continue` ends only the lap it stands in, and the loop goes on as usual. `break` would have ended the whole loop. A
lap is never repeated by either of them.
:::
:::

:::step{type=recap title="What you can do now"}
You can now:

- Repeat with a counting `for` loop, and read its three parts.
- Walk through every item, or every character, with `for...of`.
- Repeat with `while` when nobody knows the number of laps, and with `do...while` when the block must run at least once.
- Skip a lap with `continue`, leave the loop with `break`, and put a loop inside a loop.
- Keep a running total or a count: start before the loop, add inside, return after.
- Stop a runaway loop with Ctrl + C.

:::photo{src="/lesson-images/javascript/js-05-sketch.webp" alt="Sketchnote: Loops. A loop repeats a block; for counts with a variable, for...of hands you each item, or each character, in turn. Flow: start the total before the loop, check the condition, run the block, add 1 to the counter, return after the loop. Remember: for with let i from 0 while i is less than n runs n laps; less-or-equal where less-than belongs goes one past the end; a variable made inside a block lives only there; Ctrl + C stops a loop that never ends." ai="true"}
One page of notes for this chapter.
:::

Next, chapter 6: finding bugs, the detective work every programmer does every day.
:::
