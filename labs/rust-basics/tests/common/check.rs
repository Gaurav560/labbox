// Hidden checks: one @@RESULT line per task. A panic, or a todo!() still in your code, becomes a kind "not yet".
#![allow(dead_code)]
use std::fmt::Debug;
use std::panic::{self, AssertUnwindSafe};

/// The panics of the running task: where, when that is in the learner's own code ("02-variables/src/lib.rs, line 10"), and
/// the text.
static PANICS: std::sync::Mutex<Vec<(String, String)>> = std::sync::Mutex::new(Vec::new());

/// The call that the check makes next, so that a panic can say which input it was: `trying(format!("half({n})"))`.
static CALL: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());

pub fn trying(call: impl Into<String>) {
    *CALL.lock().unwrap() = call.into();
}

/// What a task's code may be waiting for when it never ends: one more sentence for the learner.
static WAITS: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());

pub fn if_it_never_ends(why: &str) {
    *WAITS.lock().unwrap() = if why.is_empty() { String::new() } else { format!(" {why}") };
}

/// " The check had called half(3).", or nothing when the test did not say.
fn called() -> String {
    let call = CALL.lock().unwrap();
    if call.is_empty() { String::new() } else { format!(" The check had called {call}.") }
}

fn esc(s: &str) -> String {
    let mut out = String::new();
    for c in s.chars() {
        match c {
            '"' | '\\' => out.extend(['\\', c]),
            c if (c as u32) < 0x20 => out += &format!("\\u{:04x}", c as u32), // a tab or a new line, as JSON writes it
            c => out.push(c),
        }
    }
    out
}

fn emit_result(task: &str, passed: bool, message: &str, expected: Option<String>, actual: Option<String>) {
    let mut line = format!("{{\"task\": \"{}\", \"passed\": {}, \"message\": \"{}\"", esc(task), passed, esc(message));
    if let (Some(e), Some(a)) = (expected, actual) {
        line += &format!(", \"expected\": \"{}\", \"actual\": \"{}\"", esc(&e), esc(&a));
    }
    println!("\n@@RESULT {line}}}"); // on a line of its own, even after a print! in the learner's code
}

pub struct Fail {
    msg: String,
    expected: Option<String>,
    actual: Option<String>,
}

/// A failure with a message only.
pub fn fail(msg: &str) -> Fail {
    Fail { msg: msg.to_string(), expected: None, actual: None }
}

/// A failure that also shows what was expected and what your code gave.
pub fn differs(msg: &str, expected: impl Debug, actual: impl Debug) -> Fail {
    Fail { msg: msg.to_string(), expected: Some(format!("{expected:?}")), actual: Some(format!("{actual:?}")) }
}

/// Two floats equal to 0.001.
pub fn close(a: f64, b: f64) -> bool {
    (a - b).abs() < 1e-3
}

/// A file of the learner's library (in src/), without its comments. Empty when there is no such file.
pub fn source(file: &str) -> String {
    let mut text = std::fs::read_to_string(format!("{}/src/{file}", env!("CARGO_MANIFEST_DIR"))).unwrap_or_default();
    while let Some(a) = text.find("/*") {
        let b = text[a..].find("*/").map_or(text.len(), |n| a + n + 2);
        text.replace_range(a..b, "");
    }
    text.lines().map(|line| line.split("//").next().unwrap_or("")).collect::<Vec<_>>().join("\n")
}

/// Is `struct Reading` or `fn parse_line` written in this source? A longer name (`struct ReadingLog`) is something else.
pub fn defines(source: &str, item: &str) -> bool {
    source.match_indices(item).any(|(at, _)| !source[at + item.len()..].starts_with(|c: char| c.is_alphanumeric() || c == '_'))
}

/// A right answer needs far less than this, so whatever still runs then never ends.
const LIMIT_SECONDS: u64 = 20;

/// Runs one task's check; your code's panics are caught and explained, and a loop without an end is stopped.
pub fn task(name: &str, check: impl FnOnce() -> Result<String, Fail>) {
    // When one task stops the whole test, run_checks.py runs the others again, each one alone.
    if std::env::var("LABBOX_ONLY").is_ok_and(|only| only != name) {
        return;
    }
    trying("");
    if_it_never_ends("");
    let (finished, wait) = std::sync::mpsc::channel::<()>();
    let hung = name.to_string();
    std::thread::spawn(move || {
        let limit = std::time::Duration::from_secs(LIMIT_SECONDS);
        if wait.recv_timeout(limit) == Err(std::sync::mpsc::RecvTimeoutError::Timeout) {
            let msg = format!("Not yet: your code was still running after {LIMIT_SECONDS} seconds, so Check stopped it. \
                Something in it never ends. Is there a loop whose condition stays true, or a wait for something that never comes?{}{}", called(), WAITS.lock().unwrap());
            emit_result(&hung, false, &msg, None, None);
            std::process::exit(1);
        }
    });
    PANICS.lock().unwrap().clear();
    panic::set_hook(Box::new(|info| {
        let own = info.location().filter(|l| l.file().contains("/src/") && !l.file().starts_with('/'));
        let at = own.map(|l| format!("{}, line {}", l.file(), l.line())).unwrap_or_default();
        PANICS.lock().unwrap().push((at, info.payload_as_str().unwrap_or_default().to_string()));
    }));
    let outcome = panic::catch_unwind(AssertUnwindSafe(check));
    drop(finished);
    let _ = panic::take_hook();
    match outcome {
        Ok(Ok(msg)) => emit_result(name, true, &msg, None, None),
        Ok(Err(f)) => emit_result(name, false, &format!("Not yet: {}", f.msg), f.expected, f.actual),
        Err(_) => {
            // A panic in a thread comes back at its join() or at the end of the scope, in words that hide the reason. Show the
            // one that caused it.
            let passed_on = |text: &str| ["Any { .. }", "a scoped thread panicked", "JoinError::Panic"].iter().any(|w| text.contains(w));
            let panics = PANICS.lock().unwrap();
            let (at, text) = panics.iter().rev().find(|(_, text)| !passed_on(text)).cloned().unwrap_or_default();
            let msg = if text.contains("not yet implemented") {
                let at = if at.is_empty() { "the function".to_string() } else { at };
                format!("Not yet: {at} still says todo!(). Replace the todo!() with your code.")
            } else {
                let at = if at.is_empty() { at } else { format!(" in {at}") };
                let loan = if text.starts_with("RefCell already") {
                    " Another loan of the same RefCell was not over yet. A loan with a name lasts until the end of its block, even when you \
                     do not use the name again. A loan in the head of an `if let`, a `match` or a `for` lasts until the end of that block. Take what \
                     you need out of the loan in a line of its own and without a name for the loan, or end it with drop()."
                } else if text.contains("ParseFloatError") || text.contains("ParseIntError") {
                    " `parse` got a text that is not only a number of this type. To see it, print it with {:?} in the line before."
                } else if text.contains("subtract with overflow") {
                    " The result would be below zero, and this type of number has none below zero."
                } else if text.starts_with("removal index") {
                    " The list is shorter than this line expects. When something is taken out of a list, everything behind it moves up by one place."
                } else if text.contains("multiply with overflow") || text.contains("add with overflow") {
                    " The result is too large for this type of number. Convert to a larger type, or to f64, before you calculate."
                } else {
                    ""
                };
                format!("Not yet: your code stopped with a panic{at}: {text}.{loan}{}", called())
            };
            emit_result(name, false, &msg, None, None);
        }
    }
}

impl From<String> for Fail {
    fn from(msg: String) -> Fail {
        fail(&msg)
    }
}
