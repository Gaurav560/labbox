:::step{type=story title="Skipped is not enough"}
Chapter 11 turned broken log lines into `None`, and Windwatch kept going. But `None` says nothing about **why**. The
technician who has to fix the sensor needs to know: was the line cut short? Was the wind field `windy`? Was the power
`22O0`, with a letter O? Each answer means a different fix.

There are two kinds of failure in a program. Some are **bugs**: a case that "cannot happen" did happen; stopping the
program (a **panic**) is right. Most are **expected trouble**: a missing file, a bad line, a network that is down.
For those, Rust has no exceptions. A function that can fail returns a **`Result`**: either `Ok(value)` or
`Err(error)`, and the caller must look at it before using the value. The `?` operator makes passing an error along a
single character.

:::mission
Turn one field into a number or a clear error message, then parse a whole line with `?`, so each broken line says
exactly what is wrong.
:::
:::

:::step{type=concept title="Result: Ok or Err" file="15-errors/examples/minute.rs" line="2-20"}
`Result` is an enum from the standard library, like `Option`, but with a value on both sides:

```rust
enum Result<T, E> {
    Ok(T),     // it worked: here is the value
    Err(E),    // it failed: here is why
}
```

You have met it already. `text.parse::<u32>()` gives `Ok(20)` for the text `20`, and an `Err` for the text `2o`. (`::<u32>`
says which type to read; people call this sign the "turbofish".)

This function reads the minutes of a clock time. It can fail in two ways, and it says which one it was:

```rust
fn minute(text: &str) -> Result<u32, String> {
    match text.parse::<u32>() {
        Ok(value) if value < 60 => Ok(value),
        Ok(value) => Err(format!("an hour has no minute {value}")),
        Err(_) => Err(format!("this is not a whole number: {text:?}")),
    }
}
```

- The return type `Result<u32, String>` is a promise: "you get a `u32`, or a `String` that explains why not". A `String` is
  the simplest kind of error; chapter 16 makes better ones.
- Every arm wraps its answer: `Ok(...)` for a value, `Err(...)` for a message.
- `Err(_)` means "an error, and I do not need to know more about it". Our own message takes its place.
- `{text:?}` prints the text **in quotes**. That way a person sees exactly what stood there, spaces and all.

The caller has to look before using the value. A `match` does it:

```rust
match minute("75") {
    Ok(value) => println!("{value} minutes after the hour"),
    Err(why) => println!("no time: {why}"),
}
```

The example's `main` calls `minute` with `20`, `75` and `2o`, and then runs that `match`:

```bash run
cd /workspace/15-errors && cargo run -q --example minute
```

```text
Ok(20)
Err("an hour has no minute 75")
Err("this is not a whole number: \"2o\"")
no time: an hour has no minute 75
```

In the third line the quotes appear as `\"`. That is only how `{:?}` prints a quote inside a quoted text.
:::

:::step{type=task task=number title="Your turn: a number, or why not" file="15-errors/src/lib.rs" line="10-14"}
Finish `number(field, what)`. `field` is one field of a log line, still a text. `what` is the name of that field, for the
message.

| The call | Return |
|---|---|
| `number("12.4", "wind speed")` | `Ok(12.4)` |
| `number(" 12.4 ", "wind speed")` | `Ok(12.4)`: spaces around the number do no harm (`.trim()` takes them off) |
| `number("windy", "wind speed")` | `Err`, with the message `wind speed is not a number: "windy"` |
| `number("22O0", "power")` | `Err`, with the message `power is not a number: "22O0"` |

The check compares the message letter by letter: the field's name, `is not a number`, a colon, and the field in quotes
(as it came, or without the spaces around it: both are right).
The number is a decimal number, an `f64`.

```bash run
cd /workspace/15-errors && cargo run -q
```

The first two lines should be `Ok(12.4)` and `Err("wind speed is not a number: \"windy\"")`. Then the program stops at the
next task's `todo!`.

The usual slip, tried on this lab's machine: the field without its quotes, `wind speed is not a number: windy`. It looks
harmless, until a field is empty or ends with a space, and nobody can see it.

Press **Check**.
:::

:::step{type=history title="Exceptions, error codes, and values"}
:::before{title="Errors you can ignore"}
C functions return error codes that are easy to ignore. Java, C++ and Python throw **exceptions**, which jump out of
the function invisibly: reading the code, you cannot tell which line might throw.
:::

**Exceptions** spread from Lisp and CLU in the **1970s** to C++ (**1990**) and Java (**1995**), which tried "checked
exceptions" that a function must declare. Languages of the ML family returned errors as **values** instead, and
**Haskell**'s `Either` did it with a type. Go (**2009**) returns an `error` value next to the result (`val, err :=`),
plain but easy to forget. Rust's `Result` is a value too, and it is harder to forget: you cannot use the good value
without opening the `Result`, and the compiler warns when you drop one unread. The `?` operator (**2016**, Rust 1.13) made
handling it short.

:::solved
**Errors that are visible in the code.** Every function that can fail says so in its type, and every `?` marks a line
where it might return early.
:::

:::timeline
- **1970s** Exceptions in CLU and Lisp.
- **1995** Java's checked exceptions.
- **2009** Go's error values.
- **2016** Rust's ? operator.
:::
:::

:::step{type=concept title="The ? operator" file="15-errors/examples/clock.rs" line="12-20"}
A bigger function calls smaller ones that can fail. What should it do with their errors? Mostly: stop, and pass the error
on to its own caller. With `match`, that takes four lines each time:

```rust
let hours = match below(24, hours) {
    Ok(value) => value,
    Err(why) => return Err(why),
};
```

This is so common that Rust has a sign for it. **`?`** after a `Result` means exactly the same: if it is `Ok`, take the
value out and go on; if it is `Err`, return that error from this function, now.

The next example turns a time like `10:20` into minutes since midnight. `below(limit, text)` is almost `minute` from
before: it gives the number if it is below the limit, and a message if not.

```rust
fn since_midnight(time: &str) -> Result<u32, String> {
    let parts: Vec<&str> = time.split(':').collect();
    let [hours, minutes] = parts[..] else {
        return Err(format!("a time looks like 10:20, not like {time:?}"));
    };
    let hours = below(24, hours)?;
    let minutes = below(60, minutes)?;
    Ok(hours * 60 + minutes)
}
```

The good path reads straight down: hours, minutes, answer. After the `?`, `hours` is a plain `u32`, so you can calculate
with it. Both exits are visible: each `?` is a place where the function may return early.

```bash run
cd /workspace/15-errors && cargo run -q --example clock
```

```text
10:20: Ok(620)
10:75: Err("75 is too big, the limit is 60")
25:75: Err("25 is too big, the limit is 24")
10: Err("a time looks like 10:20, not like \"10\"")
```

Look at the third line. Both parts of `25:75` are wrong, and only the first error came back. The function had left before
it looked at the minutes.

:::diagram{name="rs-question-mark"}
Each ? is an exit: an Err leaves the function at once, carrying its message; only Ok values continue.
:::
:::

:::step{type=example title="? in main: a missing file" file="15-errors/src/main.rs" line="1-27"}
`main` can return a `Result` too. This chapter's program does, because it reads a file, and a file can be missing:

```rust
use std::error::Error;
use std::fs;

fn main() -> Result<(), Box<dyn Error>> {
    let text = fs::read_to_string("data/t07.log")?;
    // here the program goes through the lines of the text
    Ok(())
}
```

- `fs::read_to_string(path)` reads a whole file into a `String`. It returns a `Result`, and `?` opens it.
- `()` is "no value": when `main` ends well, it has nothing to give back. It ends with `Ok(())`.
- `Box<dyn Error>` means "any kind of error". Chapter 16 and chapter 24 explain both words.

The path `data/t07.log` counts from the folder you are in. So start the program from another folder, and the file is
missing. (`-p` names the package, since `/workspace` holds one for every chapter.)

```bash run
cd /workspace && cargo run -q -p ch15-errors; echo "exit code: $?"
```

```text
Ok(12.4)
Err("wind speed is not a number: \"windy\"")
Error: Os { code: 2, kind: NotFound, message: "No such file or directory" }
exit code: 1
```

There is no panic and no crash. The `?` returned the error from `main`, Rust printed it, and the program ended with exit
code 1, which tells other programs that something went wrong (0 means "all well").
:::

:::step{type=task task=parse_reading title="Your turn: a line, or what is wrong with it" file="15-errors/src/lib.rs" line="16-25"}
Finish `parse_reading(line)`. It returns the `Reading`, or a message that says exactly what is wrong with the line.

| The line | Return |
|---|---|
| `T07,10:10,12.4,2100` | `Ok` with the turbine, the wind and the power |
| `T07,10:20,12.9` | `Err`: `expected 4 fields, found 3` (this part is written) |
| `T07,10:30,windy,2180` | `Err`: `wind speed is not a number: "windy"` |
| `T07,10:50,13.4,22O0` | `Err`: `power is not a number: "22O0"` |
| wind and power both wrong | the error of the wind, because it comes first |

`parts` holds the four fields as texts: the wind is `parts[2]`, the power is `parts[3]`. Your function from the first task
turns each into a number or a message; call the fields `wind speed` and `power`. This `Reading` has no time, only three
fields.

```bash run
cd /workspace/15-errors && cargo run -q
```

You should see six log lines, three good and three with a reason.

The usual slip, tried on this lab's machine: opening the numbers with `.unwrap()`. It compiles, and at line 3 the whole
program stops: "called `Result::unwrap()` on an `Err` value". The `?` is what turns "stop everything" into "tell the
caller".

Press **Check**.
:::

:::step{type=try title="Every broken line, explained"}
`main` reads the real file `data/t07.log` (six lines) and parses each one:

```bash run
cd /workspace/15-errors && cargo run -q
```

```text
Ok(12.4)
Err("wind speed is not a number: \"windy\"")
line 1: T07 2100 kW
line 2: expected 4 fields, found 3
line 3: wind speed is not a number: "windy"
line 4: T07 2210 kW
line 5: power is not a number: "22O0"
line 6: T07 2190 kW
3 good readings
t99: Err(Os { code: 2, kind: NotFound, message: "No such file or directory" })
```

The same six lines as chapter 11, but now each broken one says what is wrong, in words a technician can act on:
line 2 was cut short, line 3's anemometer sent text, line 5 has a letter O in the power. The good lines went straight
through `?`.

The last line asked for a file that does not exist, `data/t99.log`, this time without `?`. `read_to_string` did not crash:
it returned an `Err` with the operating system's reason (error 2, "No such file or directory"), and the program decided to
print it and to go on.
:::

:::step{type=example title="Ask the person at the keyboard" file="15-errors/examples/ask.rs" line="3-28"}
So far Windwatch has read files. Many programs ask a person instead, and people mistype even more often than sensors do. You
now have everything that a good question needs. The answer is always a text, and a `Result` says whether it is a number.

This function asks one question:

```rust
use std::io::{self, Write};

fn ask(question: &str) -> Result<String, io::Error> {
    print!("{question} ");
    io::stdout().flush()?; // the line is not finished yet, so send it to the screen now

    let mut answer = String::new();
    let bytes = io::stdin().read_line(&mut answer)?;
    if bytes == 0 {
        return Err(io::Error::other("nobody answered")); // the input has ended
    }
    Ok(answer.trim().to_string())
}
```

- `print!` is `println!` without the new line at the end, so the answer will stand next to the question. Rust sends a line to
  the screen when it is finished. This one is not, so `flush()` sends what is there. (`flush` belongs to `Write`. That is
  why the first line brings in both, the module `io` itself and `Write`.)
- `io::stdin()` is the **standard input**: what somebody types. `read_line` waits until the person presses Enter, and then
  adds the line to the `String` that you lend it with `&mut` (chapter 7). It *adds*. So every question starts with a new, empty
  `String`.
- The line comes with its line end. `trim()` takes that off, and spaces too.
- `read_line` also says how many bytes it has read. **0** means that the input has ended, and that no answer will ever come.
- All these calls fail with the same type, `io::Error`, the error of everything that reads or writes. So `?` can pass it on. And
  `io::Error::other(...)` makes such an error with words of your own.

`main` asks until the answer is a number. `break wind` ends the loop and gives its value (chapter 5):

```rust
let wind = loop {
    let answer = ask("Wind speed in m/s?")?;
    match answer.parse::<f64>() {
        Ok(wind) => break wind,
        Err(_) => println!("That is not a number: {answer:?}. Once more, please."),
    }
};
println!("{wind} m/s is {:.0} km/h", wind * 3.6);
```

Run it. The program stops after its question. It is not stuck, it is waiting for **you**. Type `windy` and press Enter, and
then `12.4`:

```bash run
cd /workspace/15-errors && cargo run -q --example ask
```

```text
Wind speed in m/s? windy
That is not a number: "windy". Once more, please.
Wind speed in m/s? 12.4
12.4 m/s is 45 km/h
```

There are two kinds of trouble here, and the program treats them differently. A wrong answer is no reason to stop, so the
`match` explains it and the loop asks again. The end of the input is a reason, because asking again cannot help, so `?`
passes it on. Try that as well: run the program again and press **Ctrl+D** instead of an answer. That ends the input, and
the program says `Error: Custom { kind: Other, error: "nobody answered" }`.

The standard input does not have to be a person. With `|` in front of it, a program reads what another program prints:

```bash run
cd /workspace/15-errors && printf 'windy\n12.4\n' | cargo run -q --example ask
```

```text
Wind speed in m/s? That is not a number: "windy". Once more, please.
Wind speed in m/s? 12.4 m/s is 45 km/h
```

The two answers are missing on the screen, because nobody typed them. And this is where the check for 0 bytes matters most.
We took it out and sent only `windy`. After that line the input was over, and the program asked the same question again and
again, several hundred thousand times in one second, until we stopped it.
:::

:::step{type=predict title="Guess first"}
:::question
In a function returning `Result<Reading, String>`, `number(parts[2], "wind speed")?` meets `"windy"`. What happens to the
next line, `number(parts[3], "power")?`?
:::
- [ ] It runs, and the function returns both errors
- [ ] It runs, and its error replaces the first one
- [x] It never runs: `?` has left the function
:::explain
`?` returns at the first error. To collect all problems in a line, check each field without `?` and gather the errors.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
When is a panic the right choice instead of a `Result`?
:::
- [x] For a bug: a state that should be impossible
- [ ] For a missing file, because there is nothing to read
- [ ] For bad input from a person, so that they notice it
:::explain
Expected trouble is a `Result`: files go missing and people mistype, and the caller can deal with it. A panic is for broken
assumptions, where carrying on would be wrong.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Where can you use `?` on a `Result`?
:::
- [ ] In every function, whatever it returns
- [x] In a function that returns a `Result` itself
- [ ] Only in `main`, because errors have to end there
:::explain
`?` returns from the function, so the function's return type must be able to carry the error. On an `Option`, `?` works in
the same way, in functions that return an `Option`.
:::
:::

:::step{type=deep-dive title="Go deeper: Result in practice"}
**map_err.** `text.parse().map_err(|e| format!("bad number: {e}"))?` converts an error in place, without a `match`.

**unwrap and expect.** `.expect("the config file is checked at start-up")` panics with a message; use it where an error
really is a bug.

**Collecting.** `lines.map(parse_reading).collect::<Result<Vec<_>, _>>()` gives `Ok(all readings)` or the first error.
:::

:::step{type=recap}
You can now:

- tell bugs (panic) from expected trouble (`Result`);
- return `Ok` or `Err` with a message a person can act on;
- pass errors up with `?`, and let `main` return a `Result`;
- read a file without crashing when it is missing;
- ask a person for a number, and ask again until the answer is one.

Next, chapter 16: error types of your own, with thiserror and anyhow.

:::photo{src="/lesson-images/rust/rs-15-notes.webp" alt="Handwritten notes about Result and the ? operator: Result: Ok(v) or Err(e); Panic = bug, Result = trouble; ? returns the error early; main can return Result; Say what is wrong, in words" ai="true"}
One page of notes for this chapter.
:::
:::
