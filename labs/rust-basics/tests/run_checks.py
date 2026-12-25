"""Hidden checks for Rust from zero. Every chapter is its own package. A check copies that one chapter into a scratch
workspace of its own (so another chapter's unfinished code, or a project the learner made with `cargo new`, never
matters), then either runs the chapter's programs and compares their output ("run"), or adds a hidden integration test
and runs it ("test"). Every task always gets one @@RESULT line. The compiler's own messages are shown in Output when
the code does not compile: they are the best help Rust gives."""
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import time

W, T, SCRATCH = "/check/workspace", "/check/tests", "/tmp/check/ws"

# chapter id, folder, mode, tasks
CHAPTERS = [
    ("why-rust", "01-why-rust", "run", ["hello_windwatch", "fix_first_errors"]),
    ("variables", "02-variables", "test", ["capacity_mw", "wind_speed"]),
    ("types", "03-types", "test", ["energy_kwh", "describe"]),
    ("functions", "04-functions", "test", ["tip_speed", "capacity_factor"]),
    ("control-flow", "05-control-flow", "test", ["status", "hours_generating"]),
    ("ownership", "06-ownership", "test", ["fix_moved_value", "add_reading"]),
    ("borrowing", "07-borrowing", "test", ["average_power", "cap_readings"]),
    ("slices-and-strings", "08-slices-and-strings", "test", ["turbine_id", "last_hour"]),
    ("structs", "09-structs", "test", ["from_line", "underperforming"]),
    ("enums", "10-enums", "test", ["classify", "peak_power"]),
    ("match", "11-match", "test", ["describe_status", "parse_line"]),
    ("modules", "12-modules", "test", ["make_public", "re_export"]),
    ("vec-and-string", "13-vec-and-string", "test", ["moving_average", "as_sentence"]),
    ("hashmap", "14-hashmap", "test", ["energy_by_turbine", "silent_turbines"]),
    ("errors", "15-errors", "test", ["number", "parse_reading"]),
    ("error-types", "16-error-types", "test", ["error_enum", "load_with_context"]),
    ("generics", "17-generics", "test", ["largest", "series_peak"]),
    ("traits", "18-traits", "test", ["impl_display", "impl_sensor"]),
    ("lifetimes", "19-lifetimes", "test", ["stronger", "zero_copy"]),
    ("closures", "20-closures", "test", ["below", "alerts"]),
    ("iterators", "21-iterators", "test", ["total_energy", "weak_turbines"]),
    ("testing", "22-testing", "own", ["test_curve", "test_parse"]),
    ("cli", "23-cli", "test", ["cli_args", "read_csv"]),
    ("smart-pointers", "24-smart-pointers", "test", ["build_chain", "shared_crew", "safety_tags"]),
    ("threads", "25-threads", "test", ["scoped_threads", "channel_alerts"]),
    ("async", "26-async", "test", ["concurrent_poll", "with_timeout"]),
    ("speed", "27-speed", "test", ["fast_parse", "borrowed_keys"]),
    ("capstone", "28-capstone", "test", ["post_reading", "summary_route"]),
]


def result(task, passed, message, expected=None, actual=None):
    line = {"task": task, "passed": passed, "message": message if passed else f"Not yet: {message}"}
    if expected is not None:
        line["expected"], line["actual"] = str(expected), str(actual)
    print("@@RESULT " + json.dumps(line), flush=True)


def first_error(log: str) -> tuple[str, str, int]:
    """The compiler's first error: its text, the file it is in (from the chapter's folder) and the line."""
    m = re.search(r"^error(?:\[E\d+\])?: (.+)$((?:\n(?!error|warning).*)*)", log, re.M)
    if not m:
        return "see Output", "", 0
    # An error inside a macro names the macro's own file first (/rustc/...), and the learner's line after ":::".
    at = re.search(r"^\s*(?:-->|:::) [^/\s][^/\s]*/([^\n]+?):(\d+):\d+$", m.group(2), re.M)
    text, line = m.group(1), int(at.group(2)) if at else 0
    if text == "mismatched types" or text.endswith("have incompatible types"):  # say which type the compiler wanted, and which one it got
        types = re.search(r"(?:\^|\|) +(expected .+, found .+)$", m.group(2), re.M)
        text += f", {types.group(1)}" if types else ""
        # A semicolon too many: the compiler points at the function's first line, and names the semicolon only in its help.
        semicolon = re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*- help: remove this semicolon to return this value", m.group(2), re.M)
        if semicolon:
            text, line = f"{text}. {SEMICOLON}", int(semicolon.group(1))
    # A semicolon too few: the compiler notices it at the next word, which can stand many lines further down.
    missing = re.search(r"^ *(\d+) \|[^\n]*\n" + NO_SEMICOLON, m.group(2), re.M)
    if missing:
        line = int(missing.group(1))
    moved = re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*(?:value (?:partially )?moved here|moved due to this method call)", m.group(2), re.M)
    if moved and re.search("of (?:partially )?moved value", text):
        text += f". It moved away in line {moved.group(1)}"
    return (text, at.group(1), line) if at else (text, "", 0)


SEMICOLON = "The semicolon at the end of this line throws its value away, so nothing comes back. Remove the semicolon."
NO_SEMICOLON = r"[^\n]*- expected one of [^\n]*`;`"


def advice(log: str) -> str:
    """The compiler's own advice under its first error, when it gives a usable one: " The compiler's advice: consider borrowing here."."""
    first = re.split(r"\n(?=error|warning)", log[re.search(r"^error", log, re.M).start():])[0]
    if re.search(r"\n" + NO_SEMICOLON, first):
        return " A semicolon is missing at the end of this line."
    if "you might have meant to compare for equality" in first:  # its first advice there is about patterns, which is something else
        return " One `=` stores a value. To ask whether two values are equal, write `==`."
    if "expected `&str` because of return type" in first and "found `String`" in first:
        return ""  # it advises to borrow the new String, and then refuses that as well: the String is gone when the function ends
    if "expected `String`, found `&String`" in first:
        return " A reference only lends the text. `.clone()` makes a text of its own."
    if re.search(r"expected `String`, found `&+str`", first):
        return " `.to_string()` makes a String out of a `&str`."
    if "store this in the heap by calling `Box::new`" in first:
        return " The type wants a box here: `Box::new(...)` around the value makes one."
    if "cannot borrow data in dereference of `Ref<" in first:
        return " `.borrow()` lends the value for reading only. For a change there is `.borrow_mut()`."
    if re.search(r"no field `\w+` on type `&+Vec<", first):
        return " This is still the whole list, and not one item of it. Is a `?` missing, where the list came out of an Option or a Result?"
    if re.search(r"no field `\w+` on type `Rc<RefCell<", first):
        return " The value is inside two wrappers. Ask the `RefCell` for it first, and then name the field."
    if re.search(r"--> [^\n]*src/main\.rs", first) and "as mutable, as it is not declared as mutable" in first:
        return " Either a `mut` is missing here, or a function in lib.rs asks for `&mut self` now, where the starter has `&self`."
    if re.search(r"--> [^\n]*src/main\.rs", first) and re.search("mismatched types|arguments? (?:was|were) supplied", first):
        return (" `main` calls your functions as the starter has them. Either this is a line of your own, or the first line of a function in lib.rs "
                "is not the one of the starter any more.")
    if re.search(r"cannot add `[^`]+` to `Vec<", first):
        return " A `Vec` does not grow with a plus sign. `push` puts one value at its end."
    if re.search(r"expected `Vec<[^`]+>`, found `&(?:mut )?Vec<", first):
        return " That is only a reference to a vector. `.clone()`, without a `&` in front, makes one with an owner of its own."
    if re.search(r"expected `&\[(\w+)\]`, found `&\1`", first):
        return " One place in square brackets gives one value. A range, with two dots in it, gives a slice."
    if re.search(r"a value of type `&(?:'\w+ )?\[[^\n]*cannot be built", first):
        return " `collect` builds something new. A slice is a view of what is there already: a `&`, the name, and a range in square brackets."
    if re.search(r"cannot return (?:reference to|value referencing) (?:local variable|temporary value)", first):
        return " This value is dropped when the function ends, so nothing may point at it afterwards. Give back a part of what came in, or the value itself."
    fields = re.search(r"(?:no field `\w+` on type|has no field named) .*?available fields? (?:are|is): ([^\n]+)", first, re.S)
    if fields:
        return f" The fields are {fields.group(1)}." if "," in fields.group(1) else f" The field is called {fields.group(1)}."
    if "of `let...else` does not diverge" in first:
        return " The block behind this `else` has to leave: with `return`, or inside a loop with `continue`. A value alone does not leave."
    if "can only be used on `Option`s, not `Result`s" in first:
        return (" This function gives an Option, and here stands a Result. `.ok()` in front of the `?` makes an Option out of it. Or take the value "
                "out with `let Ok(...) = ... else`.")
    if re.search(r"expected `Result<[^\n]+>`, found `Option<", first):
        return " What is wanted here is a Result. Its two cases are called `Ok` and `Err`. (`Some` and `None` belong to an Option.)"
    if re.search(r"expected `Option<[^\n]+>`, found `Result<", first):
        return " What is wanted here is an Option. Its two cases are called `Some` and `None`. (`Ok` and `Err` belong to a Result.)"
    if "borrowed for `'static`" in first and re.search(r"--> [^\n]*src/main\.rs", first):
        return (" `'static` in src/lib.rs means: valid as long as the whole program, and a value made in `main` is not. A lifetime with a name of "
                "its own, like `'a`, fits every caller.")
    if "expected one of" in first and re.search(r"^ *\d+ \|[^\n]*&[a-z]\w* [A-Z]", first, re.M):
        return " Is that a lifetime? Its name begins with an apostrophe, like `'a`."
    if "missing lifetime specifier" in first and re.search(r"^ *\d+ \|[^\n]*&\w+<'", first, re.M):
        return " A lifetime stands right behind the `&`, in front of the type, and not behind the type."
    if "moved due to this method call" in first and ".count()" in first:
        return " `count()` takes every piece out of the iterator to count it, so nothing is left for later."
    if re.search(r"expected type parameter `T`, found (?:integer|floating-point number)|named `(?:MIN|MAX)` found for type parameter", first):
        return " `T` may be a letter as well, so no number is right here. Begin with an item of the list."
    if "expected type parameter `T`, found `usize`" in first:
        return " That is a place in the list. The item itself is reached with the name of the list, and the place in square brackets."
    if re.search(r"expected `&\[\w+\]`, found `&Vec<T>`", first):
        return " The function that you call here takes one type only. With `T` in its first line, as in the starter, it takes all of them."
    if "arguments to this enum variant are incorrect" in first and re.search(r"\bSome\([^\n]*\n[^\n]*found `Option<|\bOk\([^\n]*\n[^\n]*found `Result<", first):
        return " What stands in the brackets is wrapped already, so either the wrapper around it is one too many, or a `?` is missing behind it."
    if "couldn't convert the error to `String`" in first:
        return " The `?` passes on the error that it finds, and this one is no String. `map_err(...)` in front of the `?` puts your own text in its place."
    method = re.search(r"no method named `(\w+)` found", first)
    if method and re.search(rf"^(?:pub )?fn {method.group(1)}\b", learners_code("lib"), re.M):
        return f" `{method.group(1)}` is a function and not a method: its name stands in front, and what it works on goes into the brackets."
    if re.search(r"no field `\w+` on type `&*Result<", first):
        return " This is a Result still, and not the value in it. `.unwrap()` takes it out, best in the line where the Result comes from."
    if "`Duration` is not a future" in first:
        return " `timeout` takes the limit first, and behind it the thing to wait for."
    if re.search(r"expected `Result<[^\n]*String>`, found `Result<[^\n]*Elapsed>`", first):
        return " Its error is Tokio's own, `Elapsed`, and yours is a text. A `match` lets you answer with an `Err(...)` of your own."
    if re.search(r"`&(?:'\w+ )?str` is not an iterator|`(?:std::string::)?String` is not an iterator", first):
        return " A text does not say in which pieces you want it. `.lines()` hands out its lines, one after the other."
    if "refutable pattern in `for` loop" in first:
        return " The head of a `for` takes every item, also a `None`. Give the item a name there, and ask with `if let` inside the loop."
    if "enum variant takes 1 argument but 2" in first:
        return " It holds one value. A pair is one value when it has brackets of its own, inside those that stand there."
    similar = re.search(r"with a similar name exists[^\n]*\n[^\n]*\n *\d+ - ([^\n]*)\n *\d+ \+ ([^\n]*)", first)
    other = [w for w in re.findall(r"\w+", similar.group(2)) if w not in re.findall(r"\w+", similar.group(1))] if similar else []
    if len(other) == 1:
        capital = " In Rust a capital letter and a small one are two different letters." if other[0].lower() in similar.group(1).lower() else ""
        return f" Did you mean `{other[0]}`?{capital}"
    if re.search(r"consider importing this (?:struct|enum|trait|function|macro|type alias|module)", first):
        use = re.search(r"\+ (use [\w:]+;)", first)
        return f" A line is missing at the top of the file{f': `{use.group(1)}`' if use else ', a `use` that brings this name in'}."
    if "borrowed data escapes outside of function" in first and "thread::spawn(" in first:
        return " A thread of `thread::spawn` may run longer than this function, so it may not borrow. A thread of the scope may: `s.spawn`."
    if "closure may outlive the current function" in first:
        return " The thread may still be at work when this block is over. With `move` in front of its two bars, the closure owns what it uses."
    if "of moved value" in first and re.search(r"has type `[\w:]*Sender<", first):
        return (" This sender is gone already: it was given away or dropped, perhaps in the turn of the loop before. Every thread that sends needs one of "
                "its own, and `clone()` makes it.")
    if "dyn Any + Send" in first:
        return " `join()` gives a Result, because the thread may have stopped with a panic. `.unwrap()` takes the value out of it."
    if re.search(r"^ *\d+ \|\s*let _ = \(", first, re.M):
        return " The line `let _ = (...)` of the starter takes it away. Remove that line: it only said \"not used yet\"."
    if "`Vec<String>` cannot be built from an iterator over elements of type" in first and re.search(r"^ *\d+ \|[^\n]*\brx\b", first, re.M):
        return " Out of the channel comes what the threads send into it. It has to be a String, one that `format!` makes."
    if re.search("cannot find attribute `(?:long|short|default_value|default_value_t)`", first):
        return " The attribute is called `arg`, and this word stands in its brackets."
    if "clap::builder::OsStr: From<" in first:
        return " `default_value` takes a text. For a value of the field's own type there is `default_value_t`."
    if "no method named `as_deref` found for struct `std::string::String`" in first:
        return " In the starter `turbine` is an `Option<String>`, because the option can be left out, and `run` counts on that."
    if re.search(r"^ *\d+ \|\s*#\[arg\(-", first, re.M):
        return " In the brackets stand words without dashes. `long` alone makes the name with its two dashes out of the field's name."
    if re.search(r"^ *\d+ \|[^\n]*\bargs\.low_kw\b", first, re.M) and "found `Option<f64>`" in first:
        return " In the starter `low_kw` is a plain `f64`: when nobody gives a limit, its default stands there."
    if re.search(r"expected an? `FnOnce\(\)[^\n]*closure, found `", first):
        return " `with_context` takes a closure, with `||` in front of the text. (`context` takes the text itself.)"
    if re.search(r"`\{closure@[^\n]*doesn't implement `std::fmt::Display`", first):
        return " `context` takes the text itself, without the `||`. A closure goes into `with_context`."
    if re.search(r"expected `([^`]+)`, found `Option<\1>`", first) and "use the `?` operator to extract" in first:
        return " The value is still inside its Option. A `?` behind it takes it out, and leaves the function with None when nothing is in there."
    if re.search(r"expected `([^`]+)`, found `Option<\1>`", first):
        return " The value is still inside its Option. A pattern takes it out: `Some(x)`, in a `match` or after `if let`."
    if re.search(r"expected `([^`]+)`, found `Result<\1, ", first):
        return (" The value is still inside its Result. A pattern takes it out: `Ok(x)`, in a `match` or after `if let`. In a function that returns "
                "a Result itself, a `?` does it.")
    if re.search(r"cannot (?:assign to|borrow) data in an index of `HashMap<", first):
        return " Square brackets only read from a map. A place that you can change comes from `entry(...)` with `or_insert(...)` behind it."
    if re.search(r"`Vec<&(?:'\w+ )?str>` cannot be built from an iterator over elements of type `&?String`", first):
        return " The list holds texts that are only lent. `.as_str()` lends the text of a String, and makes no new one."
    if "expected `&str`, found `String`" in first and "try removing the method call" in first:
        return " This is a `&str` already, before the method makes a String out of it. Leave the call out."
    if "expected `&str`, found `String`" in first:
        return " A `&` in front of a String lends it as a `&str`."
    if "non-exhaustive patterns" in first:
        return " Every case needs an arm: add one for what is not covered."
    if "cannot be applied to type `&mut " in first:
        return " What stands on the left is a reference. A star in front of it reaches the value itself."
    if "found struct variant" in first:
        return " The data of this variant has a name, so it stands in curly brackets: the name, a colon, the value."
    if re.search(r"`(?:f64|T): Ord` is not satisfied", first):
        return (" `max`, `min` and `sort` need a complete order (`Ord`), and decimal numbers have none, because of NaN. Compare two values "
                "at a time with `>`. For sorting there is `total_cmp` (chapter 13).")
    if re.search(r"expected `&str`, found (?:floating-point number|integer)", first):
        return " A text and a number cannot be compared. Make a number out of the text first, or use the one that you have."
    if re.search(r"cannot (?:multiply|divide|add|subtract|calculate)[^\n]*(?:integer|[iu](?:8|16|32|64|128|size))\b", first) and re.search(r"float|f64|f32", first):
        return (" Rust does not mix whole and decimal numbers. Make both of the same kind: `as f64`, or a point as in 60.0, makes a decimal number, and "
                "without a point it is a whole one.")
    if re.search(r"(?:by|to|from) `fn(?: item)?\(|found fn item", first):
        return " A function gives its value only when it is called: its name, and behind it its inputs in round brackets."
    if re.search(r"expected function, found `(?:f64|u32|i32|usize|\{)", first):
        return " What stands in front of round brackets is called like a function. Is a `*` missing between the two?"
    if "comparison operators cannot be chained" in first:
        return " Ask two questions and join them with `&&`: is it at least the one, and is it below the other?"
    if re.search(r"expected `(\w+)`, found `\[\1; \d+\]`", first):
        return " That is the whole array. The loop hands you its values one after the other."
    if re.search(r"expected `Result<[^\n]*String[^\n]*>`, found `Result<[^\n]*&(?:'static )?str", first):
        return " The text inside has to be a String of its own: `.to_string()` makes one out of a text in quotes."
    if re.search(r"--> [^\n]*tests/", first) and re.search(r"expected `Result<[^\n]+>`, found `(?:&str|\((?!\)))", first):
        return " A Result is compared with a Result: put `Ok(...)` around the good value, or `Err(...)` around the message."
    if re.search(r"expected `(?:f64`|[^`\n]*\bf64\b[^`\n]*`), found (?:`[iu](?:8|16|32|64|128|size)`|integer|`[^`\n]*\{integer\})", first):
        return " A whole number stands where a decimal number has to be: turn it into one, with `as f64` or with a point (60.0)."
    if "missing an `else` clause" in first:
        return " When the condition is false, this `if` gives nothing back. Say in an `else` what comes back then."
    if "you might have meant to return this value" in first or re.search(r"^ *\d+ \|\s*(?:Err|Ok)\(.*\);$\n[^\n]*declared on the enum `Result`", first, re.M):
        return " This line makes a value, and then nothing happens with it. To leave the function with it, put `return` in front."
    if re.search(r"consider importing this (?:tuple |unit )?variant", first):
        return " A variant is reached through its enum: the name of the enum, two colons, the variant."
    trait = re.search(r"trait `(\w+)` which provides `\w+` is implemented but not in scope", first)
    if trait:
        return f" It comes with the trait `{trait.group(1)}`, and a `use` line at the top of the file has to bring that in."
    if "conflicting implementations of trait `Debug`" in first:
        return " The `derive` line has written `Debug` already. For printing with {} it is the trait `Display` that you write yourself."
    if "cannot find derive macro `Display`" in first:
        return " `derive` cannot write this one: only you know how your type should read for people. Take the word out, and write an `impl` block."
    if "has an incompatible type for trait" in first:
        return " The first line of a method is the same as in the trait: what goes in, and what comes back."
    if "is not a member of trait" in first:
        return " The trait says which methods there are and what they are called. Yours has another name."
    if "not all trait items implemented" in first:
        return " Every method of the trait that has no body there needs its code here."
    if re.search(r"expected trait, found (?:struct|enum)", first):
        return " The order is always the same: `impl`, the trait, `for`, the type."
    if "visibility qualifiers are not permitted here" in first:
        return " In a block for a trait there is no `pub`: its methods are as open as the trait."
    if re.search(r"expected an `Fn\([^\n]*closure, found `bool`", first):
        return (" This is an answer already, and the function gives back a question: a closure. First the two bars with the name of its input between "
                "them, and then the comparison.")
    if "closure is expected to take 1 argument" in first:
        return " One thing goes in. Inside the closure you take the parts out of it that you need."
    if re.search(r"expected `bool`, found `&(?:'static )?str`", first):
        return " `true` and `false` are words of Rust, not texts: they stand without quotes."
    if re.search(r"cannot (?:divide|multiply|add|subtract)[^\n]*`Map<", first):
        return " `map` only says what to do with each item. It takes a `sum` at the end of the chain to make one number out of them."
    if "cannot be made by summing an iterator over elements of type `&" in first:
        return " `sum` adds up numbers. A `map` in front of it makes a number out of each item."
    if "expected expression, found `.`" in first:
        return " The line above ends with a semicolon, and that ends the whole chain. Take it away there."
    if "`bool` is a primitive type and therefore doesn't have fields" in first:
        return " Here only true or false is left, and no reading. `filter` keeps an item or drops it; `map` puts the answer of its closure in its place."
    if "expected `Result<(), Error>`, found `String`" in first:
        return " `format!` makes a new text. Here the text has to go into `f`, and `write!(f, ...)` does that."
    if "format argument must be a string literal" in first and re.search(r"^ *\d+ \|[^\n]*\bassert!\(", first, re.M):
        return " `assert!` takes one condition, true or false. To compare two values there is `assert_eq!`."
    if "format argument must be a string literal" in first:
        return (" `write!` has to know first where the text goes: `f` stands in front of the quotes." if "write!(" in first else
                " First comes a text in quotes, with a gap {} for each value, and then the values.")
    if "you might have meant to use the available field" in first:
        return " It is a field of the value itself, so `self.` stands in front of it."
    if "found `()`" in first:
        return " `()` means nothing: no value comes back here. The value itself has to stand last, without a semicolon. (println! and `push` give nothing back.)"
    if re.search(r"no field `\d+` on type `\(", first):
        return " The parts of a tuple are counted from 0."
    if first.startswith("error[E0753]"):
        return " A comment that begins with `//!` stands at the very top of a file, above all code."
    if "unexpected closing delimiter" in first:
        return " There is one closing bracket too many, or the bracket that opens it is missing further up."
    m = re.search(r"(?:^|- )help: ((?:consider|try|use|add|remove|if you meant to write a string literal)\b[^\n]*?):?$", first, re.M)
    if not m and "have incompatible types" in first:
        return " Whichever way the program goes there, a value of the same type has to come out."
    if not m and re.search(r"cannot find value `(\w+)`[^\n]*\n[^\n]*\n[^\n]*\n *\d+ \|[^\n]*=>", first):
        return " In a `match`, a name comes from the pattern of its arm: `floor @ 0..=2` is the range, and it calls the number `floor`."
    if not m and re.search(r"cannot find value `(\w+)`[^|]*\|\s*\n *\d+ \|[^\n]*\b\1\.", first) and "impl Fn(" in learners_code("lib"):
        return " In a closure, the names of its inputs stand between the two bars at its beginning."
    if not m and "cannot find value" in first:
        return " Is the name spelled as in the place where it is made (a `let`, a `for`, an input), and does that place stand further up?"
    return f" The compiler's advice: {m.group(1)}." if m else ""


def open_it(text: str) -> str:
    """What to do about "function `x` is private"."""
    if text.startswith("module "):
        return "Write `pub` in front of its `mod` line."
    half = " `pub(crate)` is not enough: it opens a name only inside the library." if "pub(crate)" in learners_code() else ""
    if text.endswith("are private"):
        return f"Write `pub` in front of each of them, in the file where they are defined.{half}"
    return f"Write `pub` in front of it, in the file where it is defined.{half}"


def learners_code(file: str = "*") -> str:
    """The learner's library without its comments: one file of src/, or all of them."""
    files = sorted(glob.glob(f"{SCRATCH}/*/src/{file}.rs"))
    return "\n".join(re.sub(r"//.*", "", open(path, encoding="utf-8", errors="replace").read()) for path in files)


# The compiler's words for "this code stands outside every function".
OUTSIDE = ("macro expansion ignores", "missing `fn`", "expected item", "non-item in item position")


# Chapter 12: the module that the learner makes.
NO_READING = ("the library has no module `reading` yet. The first two moves: the code goes into src/reading.rs, and a `mod` line in "
              "lib.rs names that file.")


def modules_help(file: str, text: str) -> str:
    """What is missing when a path leads nowhere (chapter 12). Nothing, when the compiler's words say enough."""
    if text.startswith("file not found for module"):
        return ("A `mod` line names a file, and in src/ there is none with this name." if file in ("src/lib.rs", "src/main.rs") else
                "A `mod` line looks for the file next to lib.rs only when it stands in lib.rs. Move the line there.")
    moved = learners_code("reading")
    if text.startswith("unresolved import") and "reading" in text and re.search(r"\bmod\s+reading\b", moved):
        return ("In reading.rs there is a `mod reading { ... }` around the code, and that is one module too many: the file is the module already. "
                "Take that line and its last bracket away.")
    if re.match(r"unresolved import `(?:ch12_modules|crate)::reading::", text) and not re.search(r"\b(?:struct|fn)\b", moved):
        return "The module `reading` is there, and it is empty: the code has to move from lib.rs into src/reading.rs."
    if file == "src/lib.rs" and text == "unresolved import `reading`":
        return "`use` brings in a name from a module that the library knows already. A `mod` line makes the file reading.rs such a module."
    if file == "src/lib.rs" and text.startswith(("unresolved import `farm_summary`", "the name `report` is defined multiple times")):
        return "The line has to say which function, and where it stands: the module, two colons, and the function's name."
    if file == "src/report.rs" and (text == "unresolved import `reading`" or "module or crate `ch12_modules`" in text):
        return "Inside the library, the path to another module starts with `crate`."
    return ""


def open_quote(log: str) -> str:
    """A quote that is never closed turns text into code and code into text, so the compiler complains about a later line that is
    right. The line where the open text begins: "src/main.rs, line 2", or nothing."""
    m = re.search(r"^error[^\n]*unterminated double quote string\n\s*--> ([^\s:]+):\d+:", log, re.M)
    if m and os.path.isfile(f"{SCRATCH}/{m.group(1)}"):
        for n, line in enumerate(open(f"{SCRATCH}/{m.group(1)}", encoding="utf-8", errors="replace"), 1):
            code = re.sub(r"//.*", "", re.sub(r'"(?:\\.|[^"\\])*"', "", line))
            if '"' in code.replace("'\"'", ""):
                return f"{m.group(1).split('/', 1)[1]}, line {n}"
    return ""


# What to do with a line that does not compile. In some tasks every wrong line is one to repair, and none to remove.
TRY = "Fix that line, or remove it if it was only a try of yours."
REPAIR = {"fix_first_errors": "Repair that line, and run the program again: the next message may be about another line."}


def stopped_by(log: str, blocked: str = "", then: str = TRY) -> str:
    """Which line stops the build, and what to do about it. Often it is a line that the learner added to try something."""
    text, file, line = first_error(log)
    if not file:
        return f"Cargo could not build your code: {text}. The full message is in Output."
    if "borrowed for `'static`" in log and file == "src/main.rs":
        then = ""
    if open_quote(log):
        return f"{open_quote(log)}: the text that begins here never ends, because its second quote is missing. The full message is in Output."
    if "unclosed delimiter" in text or "mismatched closing delimiter" in text:
        opened = re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*- this delimiter might not be properly closed", log, re.M) or \
            re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*- unclosed delimiter", log, re.M)
        return (f"{file}, line {opened.group(1) if opened else line}: the bracket that opens here is never closed. Look for the closing one that "
                "is missing further down, often at the end of a function. The compiler's full message is in Output.")
    if text.startswith(OUTSIDE):
        inside = "one of your test functions" if file.startswith("tests/") else "`main`" if "main" in file or "bin" in file \
            else "`main` in src/main.rs"
        what = (f"{file}, line {line}, stands outside every function ({text}). Move that line into {inside}, or remove it.")
    elif text.endswith(("is private", "are private")):
        what = f"{file}, line {line}, may not use this: {text}. {open_it(text)}"
    elif modules_help(file, text):
        what = f"{file}, line {line}, does not compile: {text}. {modules_help(file, text)}"
    elif text.endswith(SEMICOLON):
        what = f"{file}, line {line}, does not compile: {text}"
    elif "Handler<" in text:  # axum's message points at the route, and the mistake is in the function
        what = (f"{file}, line {line}, uses a function that cannot be a handler ({text}). Look at the function itself: are its "
                "parameters and its return type as in the starter, and does it let go of the lock before any `.await`?")
    elif text.startswith("unresolved import `ch12_modules::reading`"):
        what = f"{file}, line {line}, asks for the module `reading`, and {NO_READING}"
    elif text.startswith("unresolved import `crate::"):
        what = (f"{file}, line {line}, looks for something in the wrong place: {text}. In which module does it stand now, and does a "
                "`mod` line name the file of that module?")
    elif text.startswith("unresolved import"):
        what = (f"{file}, line {line}, asks for a name that is not there: {text}. Does it have the name from the task, and does it "
                "stand in the right place?")
    else:
        what = f"{file}, line {line}, does not compile: {text}.{advice(log)} {then}".rstrip()
    return f"{what}{blocked if file != 'src/lib.rs' else ''} The compiler's full message is in Output."


# Tasks that ask for a trait. Without it the compiler complains about a line of the hidden check, so name the trait.
TRAITS = {
    "impl_display": ("a `Reading` cannot be printed with {} yet. For that it needs the trait Display, in a block that begins with "
                     "`impl fmt::Display for Reading`. A method `to_string` in a plain `impl Reading` is something else: println! does "
                     "not use it."),
    "impl_sensor": ("a `PowerMeter` is not a Sensor yet. That takes a block that begins with `impl Sensor for PowerMeter`. In a plain "
                    "`impl PowerMeter` the same methods belong to the power meter alone, and not to the trait."),
}


def out_of_reach(task: str, text: str) -> str:
    """The learner's crate compiles, but the hidden check cannot use it. What is missing there, and what to do about it."""
    no_trait = re.search(r"doesn't implement|the trait bound .* is not satisfied", text)
    if task in TRAITS and no_trait:
        return TRAITS[task]
    if task == "safety_tags" and re.search(r"unresolved import `ch24_smart_pointers::tags`|(?:cannot|could not) find `tags`", text):
        return ("the library does not know src/tags.rs yet. A file in src/ belongs to it only when lib.rs names it, and other programs reach it only "
                "when that line opens it for them (chapter 12).")
    if task == "safety_tags" and text.startswith("unresolved import"):
        return "the library knows src/tags.rs now, and there is no `Board` in it yet. It has to stand in this file, and it has to be open for others."
    if task == "safety_tags" and "as mutable, as it is not declared as mutable" in text:
        return ("your code compiles, but the lines of the task do not compile with it: the `board` there is not `mut`, and one of your methods asks for "
                "`&mut self`. With `&self`, a value can still be changed when it is inside a RefCell, as in report_fault.")
    if task == "safety_tags" and re.search(r"cannot move out of|use of moved value", text):
        return ("your code compiles, but the lines of the task do not compile with it: one of your methods takes the board away from its caller. "
                "`&self` in the brackets only borrows it.")
    if task == "safety_tags" and text.startswith("arguments to this method are incorrect"):
        return ('your code compiles, but the lines of the task do not compile with it: `board.hang("T12", "Asha")` hands over two texts in quotes, and '
                "each of them is a `&str`.")
    if task == "re_export" and text.endswith("is private") and "pub(crate)" in learners_code("lib"):
        return "`pub(crate)` opens the name only inside this library. Other programs need the plain word `pub`."
    if task == "re_export" and text.endswith("is private"):
        return ("lib.rs knows the name `farm_summary` now, but only for itself: a plain `use` is private, like everything else. Which word "
                "opens it for others?")
    if task == "re_export" and text.startswith("unresolved import"):
        return ("there is no `farm_summary` at the top of the library yet, only the one inside `report`. The second path takes one line in "
                "lib.rs, and the name stays the same.")
    if task == "make_public" and text == "struct `Reading` is private" and not re.search(r"\bstruct\s+Reading\b", learners_code("reading")):
        return "`parse_line` has moved, and `Reading` has not: the struct belongs in src/reading.rs too, with the two lines above it."
    if task == "make_public" and text.startswith("unresolved import `ch12_modules::reading`"):
        return NO_READING
    if task == "make_public" and re.match(r"unresolved imports? `ch12_modules::reading::", text) and not re.search(r"\b(?:struct|fn)\b", learners_code("reading")):
        return "the module `reading` is there, and it is empty: the code has to move from lib.rs into src/reading.rs."
    if text.endswith(("is private", "are private")):
        advice = open_it(text)
    elif re.search(r"variant `[^`]+` has no field named", text):
        advice = "Data with a name stands in curly brackets behind the variant: the name of the task, a colon, the type."
    elif task == "error_enum" and text.startswith("mismatched types"):
        advice = "The field `kw` has to be an f64: a power can have a fraction."
    elif re.search(r"unresolved import|cannot find|could not find|no .* (?:named|found)|has no field", text):
        advice = "Compare the names with the task, and look whether each of them stands in the right place."
    elif text.startswith("mismatched types") or "argument" in text:
        advice = "The inputs of a function and what it returns have to be of the types in the task."
    elif no_trait or "cannot be applied" in text:
        advice = "Compare the first line of the function, and any `derive` line above your types, with the starter."
    else:
        advice = "Compare the names and the types with the task."
    return f"your code compiles, but Check cannot use it yet: {text}. {advice}"


def panic_line(log: str) -> str:
    """Where a program stopped, and with which words: "line 9: attempt to subtract with overflow"."""
    m = re.search(r"panicked at (?:[^\n]*?)([^\s/]+/[^\s/]+\.rs|[^\s]+\.rs):(\d+):\d+:\n([^\n]*)", log)
    return f"line {m.group(2)}: {m.group(3)}" if m else ""


def show_errors(folder: str, log: str) -> None:
    errors = [b for b in re.split(r"\n(?=error|warning)", log) if b.startswith("error")]
    print(f"---- {folder}: the compiler says ----")
    print("\n\n".join(errors[:3])[:3000])


# The scratch workspace has its own Cargo.toml, not the learner's: `cargo new` inside /workspace adds a member to that
# one, and Cargo stops when a member's folder is missing.
WORKSPACE = """[workspace]
resolver = "3"
members = ["{folder}"]

[workspace.package]
version = "0.1.0"
edition = "2024"
"""


def scratch(folder: str) -> str:
    work = SCRATCH
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    with open(f"{work}/Cargo.toml", "w") as f:
        f.write(WORKSPACE.format(folder=folder))
    # shutil.copy makes files with the time of now. With their old times Cargo could take an earlier build for a fresh one.
    shutil.copytree(f"{W}/{folder}", f"{work}/{folder}", ignore=shutil.ignore_patterns("target"), copy_function=shutil.copy)
    return work


def package(folder: str) -> str:
    return re.search(r'^name\s*=\s*"([^"]+)"', open(f"{W}/{folder}/Cargo.toml").read(), re.M).group(1)


def trimmed(text: str) -> list[str]:
    return [line.rstrip() for line in text.rstrip().splitlines()]


def left_over(out: str) -> str:
    """The remark for an output that looks right on the screen and is still not quite the text, or an empty text."""
    at = next((n for n, line in enumerate(out.split("\n"), 1) if line.strip() and line != line.rstrip()), 0)
    if at:
        return f" One thing to tidy up: line {at} ends with a space. Nobody sees it on the screen, but another program that reads the output does."
    if not out.endswith("\n"):
        return (" One thing to tidy up: `print!` leaves the last line open, so the terminal goes on right behind your text. `println!` ends the "
                "line.")
    return "" if out == out.rstrip() + "\n" else " One thing to tidy up: your program prints an empty line at the very end."


# A program that only prints the finished text is not the repaired one: run it once more with other numbers.
# task: ([(name, its number in the learner's program, the new number)], what it must print then, why it is not right yet)
AGAIN = {
    "fix_first_errors": ([("turbines", "40", "20"), ("rated_mw", "2.5", "3.5")], "Turbines: 20\nCapacity: 70 MW\n",
                         "for 40 turbines of 2.5 MW the text is right. Check ran your program once more, with 20 turbines of 3.5 MW, "
                         "and then it is not. Does a number stand in a println!, where the name `turbines` or `rated_mw` should be?"),
}


def run_mode(cid, folder, tasks, work, pkg):
    messages = json.load(open(f"{T}/{cid}/messages.json"))

    def run(task):
        return subprocess.run(["cargo", "run", "-q", "-p", pkg, "--bin", task], cwd=work, capture_output=True,
                              text=True, timeout=120)

    for task in tasks:
        src = f"{work}/{folder}/src/bin/{task}.rs"
        if not os.path.isfile(src):
            result(task, False, f"could not find src/bin/{task}.rs in {folder}/. Keep the file and its name.")
            continue
        want = open(f"{T}/{cid}/{task}.out").read()
        p = run(task)
        got, lines, tidy = trimmed(p.stdout), trimmed(want), left_over(p.stdout)
        more = [line for line in got if line not in lines]
        joined = p.stdout.replace("\n", "") == want.replace("\n", "")
        if p.returncode != 0 and "could not compile" in p.stderr:
            show_errors(folder, p.stderr)
            result(task, False, stopped_by(p.stderr, then=REPAIR.get(task, TRY)))
        elif p.returncode != 0:
            print(p.stderr[-2000:])
            at = panic_line(p.stderr)
            result(task, False, f"src/bin/{task}.rs stops at {at}. Fix that line, or remove it if it was only a try of "
                                "yours." if at else f"src/bin/{task}.rs did not run to its end. The message is in Output.")
        elif not p.stdout.strip():
            result(task, False, "the program runs, but it prints nothing. Rust starts in `main`: is there a println! in it, and do its "
                                "lines stand without // in front?", want.strip(), "")
        elif joined and len(got) < len(lines):
            result(task, False, "the text is right, but a line does not end where it should. `println!` ends its line, and `print!` does "
                                "not.", want.strip(), p.stdout.strip())
        elif more and [line for line in got if line in lines] == lines:
            result(task, False, f"the right lines are there, but your program also prints {repr(more[0]) if more[0].strip() else 'an empty line'}. "
                                "Remove what prints it.", want.strip(), p.stdout.strip())
        elif got != lines:
            result(task, False, messages["wrong"], want.strip(), p.stdout.strip())
        elif task in AGAIN:
            numbers, want2, why = AGAIN[task]
            code, lost = open(src).read(), []
            for name, old, new in numbers:  # `let turbines = 40`, also with a type (`: i32`, 40u32, 40.0)
                code, n = re.subn(rf"(\blet\s+(?:mut\s+)?{name}\s*(?::\s*\w+\s*)?=\s*){re.escape(old)}(?!\d)", rf"\g<1>{new}", code, count=1)
                lost += [] if n else [f"`let {name} = {old};`"]
            with open(src, "w") as f:
                f.write(code)
            p = run(task)
            passed = not lost and trimmed(p.stdout) == trimmed(want2)
            if lost:
                why = (f"the text is right. Check also runs your program with two other numbers, and it does not find the line {' or '.join(lost)} "
                       "for that. Keep both numbers where they were, and let the program calculate the capacity from them.")
            result(task, passed, messages["passed"] + tidy if passed else why, want2.strip() if not passed and not lost else None,
                   p.stdout.strip() if not passed and not lost else None)
        else:
            result(task, True, messages["passed"] + tidy)


# For "own" chapters: the learner's test function for each task, and the bugs it must catch. Each bug is one small change
# in the reference library: (what goes wrong, the right code, the wrong code).
OWN = {
    "test_curve": ("power_curve_edges", [
        ("the storm stop starts above 25 m/s instead of at 25", "wind_ms >= 25.0", "wind_ms > 25.0"),
        ("the storm stop starts at 24 m/s already", "wind_ms >= 25.0", "wind_ms >= 24.0"),
        # With `wind_ms < 2.0` alone the cube gives -0.003 kW at 2.9 m/s: a test that compares with a small distance, as the
        # lesson teaches, could never notice it. So this turbine makes 30 kW from 2 m/s on.
        ("the turbine starts at 2 m/s instead of at 3", "if wind_ms < 3.0 ||",
         "if (2.0..3.0).contains(&wind_ms) {\n        30.0\n    } else if wind_ms < 2.0 ||"),
        ("the power between 3 and 12 m/s is too large", ".powi(3)", ".powi(2)"),
        ("the power between 3 and 12 m/s is too small (then the difference is below zero, and only `.abs()` takes the minus away)",
         ".powi(3)", ".powi(4)"),
    ]),
    "test_parse": ("parse_rejects_broken_lines", [
        ("the error for a bad power shows the text of the wind instead", 'format!("bad power {:?}", parts[3])',
         'format!("bad power {:?}", parts[2])'),
        ("a line with three fields is not refused with an error", "parts.len() != 4", "parts.len() > 4"),
        ("wind and power are mixed up in the answer for a good line", "to_string(), wind, power)", "to_string(), power, wind)"),
    ]),
}


def own_mode(cid, folder, tasks, work, pkg):
    """The learner wrote the tests (tests/windwatch.rs). Each test must pass on the reference library and fail when
    a bug is planted in it."""
    reference = open(f"{T}/{cid}/lib_reference.rs").read()
    path = f"{work}/{folder}/tests/windwatch.rs"
    if not os.path.isfile(path):
        for t in tasks:
            result(t, False, f"could not find tests/windwatch.rs in {folder}/. Keep the file and its name.")
        return
    mine = open(path).read()

    def passes(name, lib):
        with open(f"{work}/{folder}/src/lib.rs", "w") as f:
            f.write(lib)
        p = subprocess.run(["cargo", "test", "-q", "-p", pkg, "--test", "windwatch", "--", "--exact", name],
                           cwd=work, capture_output=True, text=True, timeout=60)
        return p.returncode == 0, p.stdout + p.stderr

    for t in tasks:
        name, bugs = OWN[t]
        if f"fn {name}(" not in mine:
            result(t, False, f"keep the test function {name} in tests/windwatch.rs.")
            continue
        ok, log = passes(name, reference)
        if "could not compile" in log:
            show_errors(folder, log)
            result(t, False, stopped_by(log, " Until then, none of your tests can run."))
        elif not ok and "not yet implemented" in log:
            result(t, False, f"{name} still says todo!(). Replace the todo!() with your asserts.")
        elif not ok:
            print(log[-1500:])
            # The line that did not hold: assert_eq! shows both values, assert! only its condition.
            at = re.search(r"panicked at \S*tests/windwatch\.rs:(\d+):\d+:\n([^\n]*)(?:\n\s*left: ([^\n]*)\n\s*right: ([^\n]*))?", log)
            if at:
                held = f"left: {at.group(3)}, right: {at.group(4)}" if at.group(3) else at.group(2)
                result(t, False, f"{name} fails on the correct code, so it expects something wrong. Look at line {at.group(1)}.",
                       "a line that holds on the correct code", held)
            else:
                result(t, False, f"{name} fails on the correct code, so it expects something wrong. Its message is in Output.")
        elif "1 passed" not in log:
            result(t, False, f"Cargo did not find a test called {name}. Keep #[test] above the function, and do not put it "
                             "inside another module.")
        else:
            missed = next((bug for bug, good, bad in bugs if passes(name, reference.replace(good, bad))[0]), None)
            if missed:
                result(t, False, f"{name} passes on the correct code, and it still passes when {missed}. Add an assert that "
                                 "notices this.", "the test fails with this bug", "it passed")
            else:
                result(t, True, f"Your test passes on the correct code and catches all {len(bugs)} planted bugs.")


def test_mode(cid, folder, tasks, work, pkg):
    """One hidden test for the chapter (check.rs), and one of its own (check_<task>.rs) for each task whose test would not
    even compile until that task is done (like a missing `pub use`): those are built one by one."""
    alone = [t for t in tasks if os.path.exists(f"{T}/{cid}/check_{t}.rs")]
    if len(alone) < len(tasks):
        run_tests(folder, [t for t in tasks if t not in alone], work, pkg, {"labbox_check": f"{T}/{cid}/check.rs"})
    for t in alone:
        run_tests(folder, [t], work, pkg, {f"labbox_{t}": f"{T}/{cid}/check_{t}.rs"})


FLOOD = 5_000_000  # bytes: a program that prints more than this prints in a loop without an end


def limited(args: list[str], work: str, only: str = "") -> tuple[str, str, bool]:
    """Runs the hidden test: what it printed, its errors, and whether it was stopped because it printed without an end
    (that much text would fill the memory). An endless loop without a print is stopped by the test itself (check.rs)."""
    env = {**os.environ, "LABBOX_ONLY": only} if only else None
    names, end, flood = ["/tmp/check/out", "/tmp/check/err"], time.monotonic() + 200, False
    with open(names[0], "wb") as out, open(names[1], "wb") as err:
        p = subprocess.Popen(args, cwd=work, stdout=out, stderr=err, env=env, start_new_session=True)
        while p.poll() is None:
            flood = sum(map(os.path.getsize, names)) > FLOOD
            if flood or time.monotonic() > end:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                if not flood:
                    raise subprocess.TimeoutExpired(args, 200)
                break
            time.sleep(0.05)
    return (*(open(name, errors="replace").read() for name in names), flood)


def why_stopped(out: str, flood: bool) -> str:
    """The test program ended before it could judge a task. What did the learner's code do?"""
    if flood:
        return "your code prints without an end, so Check stopped it. Is there a loop that never ends?"
    if "has overflowed its stack" in out:
        return ("your function calls itself again and again, until the memory for calls (the stack) is full. Does each call get "
                "a smaller piece than the one before, and is there a case without another call?")
    if "signal: 9" in out:
        return "your code used up all the memory, so it was stopped. Is there a loop that adds to a list and never ends?"
    m = re.search(r"\(exit (?:status|code): (\d+)\)", out)
    if m:
        return (f"your code ended the whole program (exit code {m.group(1)}) before Check was done. Is there a "
                "`std::process::exit` in it?")
    return "the checks could not finish; see Output."


def run_tests(folder, tasks, work, pkg, targets):
    os.makedirs(f"{work}/{folder}/tests", exist_ok=True)
    for name, src in targets.items():
        with open(f"{work}/{folder}/tests/{name}.rs", "w") as f:
            f.write(open(f"{T}/common/check.rs").read() + "\n" + open(src).read())
    args = ["cargo", "test", "-q", "-p", pkg]
    for name in targets:
        args += ["--test", name]
    args += ["--", "--nocapture", "--test-threads=1"]

    def results(out: str) -> set[str]:
        # The mark may stand behind something that the learner's code printed without a line break, like print!("x").
        lines = [line[line.index("@@RESULT "):] for line in out.splitlines() if "@@RESULT " in line]
        for line in lines:
            print(line, flush=True)
        return {json.loads(line[9:])["task"] for line in lines}

    out, err, flood = limited(args, work)
    done = results(out)
    missing = [t for t in tasks if t not in done]
    if missing and "could not compile" in err:
        show_errors(folder, err)
        text, file, _ = first_error(err)
        for t in missing:
            if file.startswith("tests/labbox_"):  # the learner's crate compiled; the check cannot reach what it needs
                result(t, False, out_of_reach(t, text))
            else:
                result(t, False, stopped_by(err, " Until then, your functions cannot be tested."))
    else:
        for t in missing:  # one task stopped the whole test: judge each of the others alone
            if len(tasks) > 1:
                out, err, flood = limited(args, work, only=t)
            if len(tasks) == 1 or t not in results(out):
                print(out[:500] if flood else (out + err)[-2000:])
                result(t, False, why_stopped(out + err, flood))
    for name in targets:
        os.remove(f"{work}/{folder}/tests/{name}.rs")


for cid, folder, mode, tasks in CHAPTERS:
    if os.environ.get("LABBOX_CHAPTER") and os.environ["LABBOX_CHAPTER"] != cid:
        continue
    if not os.path.isfile(f"{W}/{folder}/Cargo.toml"):
        for t in tasks:
            result(t, False, f"could not find the folder {folder}/ in your workspace.")
        continue
    work, pkg = scratch(folder), package(folder)
    try:
        {"run": run_mode, "test": test_mode, "own": own_mode}[mode](cid, folder, tasks, work, pkg)
    except subprocess.TimeoutExpired:
        for t in tasks:
            result(t, False, "your code ran for too long (an endless loop?). Check your loops and try again.")
