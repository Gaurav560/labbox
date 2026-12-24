"""Hidden checks for Rust from zero. Every chapter is its own package. A check copies that one chapter into a scratch
workspace of its own (so another chapter's unfinished code, or a project the learner made with `cargo new`, never
matters), then either runs the chapter's programs and compares their output ("run"), or adds a hidden integration test
and runs it ("test"). Every task always gets one @@RESULT line. The compiler's own messages are shown in Output when
the code does not compile: they are the best help Rust gives."""
import json
import os
import re
import shutil
import signal
import subprocess
import time

W, T = "/check/workspace", "/check/tests"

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
    ("smart-pointers", "24-smart-pointers", "test", ["build_chain", "shared_crew"]),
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
    if text == "mismatched types":  # say which type the compiler wanted, and which one it got
        types = re.search(r"\^ (expected .+, found .+)$", m.group(2), re.M)
        text += f", {types.group(1)}" if types else ""
        # A semicolon too many: the compiler points at the function's first line, and names the semicolon only in its help.
        semicolon = re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*- help: remove this semicolon to return this value", m.group(2), re.M)
        if semicolon:
            text, line = f"{text}. {SEMICOLON}", int(semicolon.group(1))
    moved = re.search(r"^ *(\d+) \|[^\n]*\n[^\n]*value moved here", m.group(2), re.M)
    if moved and "of moved value" in text:
        text += f". It moved away in line {moved.group(1)}"
    return (text, at.group(1), line) if at else (text, "", 0)


SEMICOLON = "The semicolon at the end of this line throws its value away, so nothing comes back. Remove the semicolon."


def advice(log: str) -> str:
    """The compiler's own advice under its first error, when it gives a usable one: " The compiler's advice: consider borrowing here."."""
    first = re.split(r"\n(?=error|warning)", log[re.search(r"^error", log, re.M).start():])[0]
    if "you might have meant to compare for equality" in first:  # its first advice there is about patterns, which is something else
        return " One `=` stores a value. To ask whether two values are equal, write `==`."
    if "expected `&str` because of return type" in first and "found `String`" in first:
        return ""  # it advises to borrow the new String, and then refuses that as well: the String is gone when the function ends
    if "non-exhaustive patterns" in first:
        return " Every case needs an arm: add one for what is not covered."
    if "cannot be applied to type `&mut " in first:
        return " What stands on the left is a reference. A star in front of it reaches the value itself."
    if "found struct variant" in first:
        return " The data of this variant has a name, so it stands in curly brackets: the name, a colon, the value."
    if re.search(r"`(?:f64|T): Ord` is not satisfied", first):
        return (" `max`, `min` and `sort` need a complete order (`Ord`), and decimal numbers have none, because of NaN. Compare two values "
                "at a time with `>`. For sorting there is `total_cmp` (chapter 13).")
    m = re.search(r"(?:^|- )help: ((?:consider|try|use|add|remove|you might have meant to use the available field)\b[^\n]*?):?$", first, re.M)
    return f" The compiler's advice: {m.group(1)}." if m else ""


def open_it(text: str) -> str:
    """What to do about "function `x` is private"."""
    return "Write `pub` in front of its `mod` line." if text.startswith("module ") else "Write `pub` in front of it, in the file where it is defined."


# The compiler's words for "this code stands outside every function".
OUTSIDE = ("macro expansion ignores", "missing `fn`", "expected item", "non-item in item position")


# Chapter 12: the module that the learner makes.
NO_READING = ("the library has no module `reading` yet. The first two moves: the code goes into src/reading.rs, and a `mod` line in "
              "lib.rs names that file.")


def stopped_by(log: str, blocked: str = "") -> str:
    """Which line stops the build, and what to do about it. Often it is a line that the learner added to try something."""
    text, file, line = first_error(log)
    if not file:
        return f"Cargo could not build your code: {text}. The full message is in Output."
    if text.startswith(OUTSIDE):
        inside = "one of your test functions" if file.startswith("tests/") else "`main`" if "main" in file or "bin" in file \
            else "`main` in src/main.rs"
        what = (f"{file}, line {line}, stands outside every function ({text}). Move that line into {inside}, or remove it.")
    elif text.endswith("is private"):
        what = f"{file}, line {line}, may not use this: {text}. {open_it(text)}"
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
        what = f"{file}, line {line}, does not compile: {text}.{advice(log)} Fix that line, or remove it if it was only a try of yours."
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
    if task == "re_export" and text.endswith("is private"):
        return ("lib.rs knows the name `farm_summary` now, but only for itself: a plain `use` is private, like everything else. Which word "
                "opens it for others?")
    if task == "re_export" and text.startswith("unresolved import"):
        return ("there is no `farm_summary` at the top of the library yet, only the one inside `report`. The second path takes one line in "
                "lib.rs.")
    if task == "make_public" and text.startswith("unresolved import `ch12_modules::reading`"):
        return NO_READING
    if text.endswith("is private"):
        advice = open_it(text)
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
    work = "/tmp/check/ws"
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


# A program that only prints the finished text is not the repaired one: run it once more with another number.
# task: (the number in the learner's program, the new number, what it must print then, why)
AGAIN = {
    "fix_first_errors": (r"(\blet\s+(?:mut\s+)?turbines\s*(?::\s*\w+\s*)?=\s*)40\b", r"\g<1>20",
                         "Turbines: 20\nCapacity: 50 MW\n",
                         "your program prints the right text for 40 turbines, but not for 20. Keep 40 in `turbines` and "
                         "2.5 in `rated_mw`, and let the program calculate the capacity from them."),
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
        got, lines = trimmed(p.stdout), trimmed(want)
        more = [line for line in got if line not in lines]
        if p.returncode != 0 and "could not compile" in p.stderr:
            show_errors(folder, p.stderr)
            result(task, False, stopped_by(p.stderr))
        elif p.returncode != 0:
            print(p.stderr[-2000:])
            at = panic_line(p.stderr)
            result(task, False, f"src/bin/{task}.rs stops at {at}. Fix that line, or remove it if it was only a try of "
                                "yours." if at else f"src/bin/{task}.rs did not run to its end. The message is in Output.")
        elif p.stdout != want and trimmed(p.stdout) == trimmed(want):
            result(task, False, "the text is right, but there is a space too many or an empty line at the end of what "
                                "the program prints. Look inside the quotes.", want.strip(), p.stdout.strip())
        elif more and [line for line in got if line in lines] == lines:
            result(task, False, f"the right lines are there, but your program also prints: {more[0]!r}. Remove what prints "
                                "it.", want.strip(), p.stdout.strip())
        elif p.stdout != want:
            result(task, False, messages["wrong"], want.strip(), p.stdout.strip())
        elif task in AGAIN:
            find, put, want2, why = AGAIN[task]
            code, n = re.subn(find, put, open(src).read(), count=1)
            with open(src, "w") as f:
                f.write(code)
            p = run(task)
            passed = n == 1 and p.stdout == want2
            result(task, passed, messages["passed"] if passed else why, want2.strip() if not passed else None,
                   p.stdout.strip() if not passed else None)
        else:
            result(task, True, messages["passed"])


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
        ("the power between 3 and 12 m/s is wrong", ".powi(3)", ".powi(2)"),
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
    """One hidden test for the chapter (check.rs), or one per task (check_<task>.rs) when a task's test would not
    even compile until that task is done (like a missing `pub use`): then each task is built on its own."""
    if os.path.exists(f"{T}/{cid}/check.rs"):
        run_tests(folder, tasks, work, pkg, {"labbox_check": f"{T}/{cid}/check.rs"})
    else:
        for t in tasks:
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
