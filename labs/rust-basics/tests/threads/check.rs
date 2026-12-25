use ch25_threads::*;
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::time::Duration;

/// Notes the largest piece of memory that anybody asks for: a copy of a long log shows here.
struct Largest;
static LARGEST: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Largest {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        LARGEST.fetch_max(layout.size(), Ordering::Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, memory: *mut u8, layout: Layout) {
        unsafe { System.dealloc(memory, layout) }
    }
}
#[global_allocator]
static MEMORY: Largest = Largest;

/// Runs something and counts the threads it started. Every new thread gets the next free number, so a thread of our own
/// before and one after show how many numbers were taken in between.
fn threads_started<T>(run: impl FnOnce() -> T) -> (T, usize) {
    let number = || {
        let id = std::thread::spawn(|| std::thread::current().id()).join().unwrap();
        format!("{id:?}").chars().filter(char::is_ascii_digit).collect::<String>().parse::<usize>().unwrap()
    };
    let before = number();
    let answer = run();
    (answer, number() - before - 1)
}

/// The threads of this program, by the names of their folders in /proc.
fn threads() -> Vec<String> {
    let list = std::fs::read_dir("/proc/self/task").into_iter().flatten().flatten();
    list.map(|e| e.file_name().to_string_lossy().into_owned()).collect()
}

/// Is this thread still at work? One that has finished can stay in the list for a moment, above all on a busy machine. The
/// kernel has marked it as leaving by then: PF_EXITING, the bit 4 in the flags, field 9 of its stat file.
fn at_work(thread: &str) -> bool {
    let stat = std::fs::read_to_string(format!("/proc/self/task/{thread}/stat")).unwrap_or_default();
    let flags = stat.rsplit(')').next().and_then(|rest| rest.split_whitespace().nth(6)).and_then(|f| f.parse::<u32>().ok());
    flags.is_some_and(|f| f & 4 == 0)
}

/// How many threads of something work side by side? A watcher looks again and again: first who is there, then who of them is at
/// work, and notes the most that it saw at three looks. When each thread starts only after the one before was joined, that is one.
fn side_by_side<T>(run: impl FnOnce() -> T) -> usize {
    let (before, done) = (OnceLock::new(), AtomicBool::new(false));
    std::thread::scope(|s| {
        let watcher = s.spawn(|| {
            let old: &Vec<String> = before.wait();
            let mut looks = Vec::new();
            while !done.load(Ordering::Relaxed) {
                let new: Vec<String> = threads().into_iter().filter(|t| !old.contains(t)).collect();
                looks.push(new.iter().filter(|t| at_work(t)).count());
                std::thread::sleep(Duration::from_micros(50));
            }
            looks.sort_unstable_by(|a, b| b.cmp(a));
            looks.get(2).copied().unwrap_or(0)
        });
        before.set(threads()).unwrap();
        let outcome = std::panic::catch_unwind(std::panic::AssertUnwindSafe(run));
        done.store(true, Ordering::Relaxed); // after a panic, too, or the watcher would never stop
        if let Err(panic) = outcome {
            std::panic::resume_unwind(panic);
        }
        watcher.join().unwrap()
    })
}

#[test]
fn labbox_checks() {
    task("scoped_threads", || {
        let logs = |size: usize| -> Vec<Vec<f64>> { (0..12).map(|t| (0..size).map(|i| (i % 997 + t) as f64).collect()).collect() };
        // The first log is far longer than the others, so its thread is ready last. Sums in the order in which the threads
        // finish are then never in the order of the logs.
        let mut uneven = logs(1000);
        uneven[0] = uneven[0].repeat(2000);
        let want: Vec<f64> = uneven.iter().map(|l| l.iter().sum()).collect();
        LARGEST.store(0, Ordering::Relaxed);
        let (got, started) = threads_started(|| parallel_totals(&uneven));
        let copied = LARGEST.load(Ordering::Relaxed) >= size_of_val(&uneven[0][..]);
        if got.len() != want.len() {
            return Err(differs("Twelve logs should give twelve sums. How many came back?", want.len(), got.len()));
        }
        // Every sum is another one, so each tells from which log it comes.
        let from: Vec<Option<usize>> = got.iter().map(|sum| want.iter().position(|w| w == sum).map(|i| i + 1)).collect();
        if let Some(wrong) = from.iter().position(|log| log.is_none()) {
            return Err(differs(&format!("The sum of log number {} is wrong:", wrong + 1), want[wrong], got[wrong]));
        }
        let from: Vec<usize> = from.into_iter().flatten().collect();
        if !from.is_sorted() || got != want {
            return Err(differs("The sums are right, but not in the order of the logs. Your list has the sums of these logs, one after the other:", (1..=12).collect::<Vec<_>>(), from));
        }
        if started == 0 {
            return Err(fail("the sums are right, but your code started no thread. Each log should be added up on a thread of its own."));
        }
        if started < 12 {
            return Err(differs("Each of the twelve logs should get a thread of its own.", "12 threads", format!("{started} threads")));
        }
        if copied {
            return Err(fail("the sums are right, but your code copies the logs. A thread in a thread::scope may borrow them, so nothing \
                has to be copied."));
        }
        // Twelve threads at work together, or one after the other? Longer logs make it visible, the first one above all: the
        // others have to start while its thread is still busy. A slow machine gets four tries. All twelve are there at once then,
        // and more than half of them is enough for the check.
        let mut most = 0;
        for size in [300_000, 600_000, 1_200_000, 1_200_000] {
            let mut big = logs(size);
            big[0] = big[0].repeat(4);
            most = most.max(side_by_side(|| parallel_totals(&big)));
            if most > 6 {
                break;
            }
        }
        if (2..=6).contains(&most) {
            return Err(differs("only a few of your threads work at the same time: the next ones wait until these have finished. Start all twelve \
                                first and keep their handles, then join them.", "12 threads at the same time", format!("{most} at the same time")));
        }
        if most < 2 {
            return Err(fail("your threads run one after the other: the next one starts only when the one before has finished. Start all \
                of them first and keep their handles, then join them."));
        }
        if !parallel_totals(&[]).is_empty() {
            return Err(fail("Without any log there are no sums: an empty list."));
        }
        Ok("Twelve threads at work together, borrowed logs, and the answers in order.".into())
    });
    task("channel_alerts", || {
        let logs = vec![("T07".to_string(), vec![2100.0, 200.0]), ("T12".to_string(), vec![140.0, 165.0, 90.0]),
                        ("T19".to_string(), vec![305.0, 150.0])];
        trying("collect_alerts for three turbines and a limit of 200 kW");
        if_it_never_ends("A receiver waits for as long as anybody could still send. Which sender is still there when every turbine has been counted?");
        let sorted = |lines: &[String]| -> Vec<String> {
            let mut lines = lines.to_vec();
            lines.sort();
            lines
        };
        let not_sorted = "Every line is right, and only their order is not. They come back sorted, in whatever order the turbines stand in `logs`, and \
                          whichever thread was ready first.";
        let (got, started) = threads_started(|| collect_alerts(&logs, 200.0));
        let want = ["T12: 3 low readings", "T19: 1 low readings"];
        if got != want {
            let lines = |id: &str| got.iter().filter(|line| line.starts_with(id)).count();
            let numbers = |lines: &[String]| -> Vec<String> { lines.iter().map(|l| l.chars().filter(char::is_ascii_digit).collect()).collect() };
            let why = if sorted(&got) == want {
                not_sorted
            } else if got.is_empty() {
                "Not one line came back. Each turbine's thread counts, and then it sends its line."
            } else if lines("T07") > 0 {
                "T07 has 2100 and exactly 200 kW. 200 is not below the limit of 200, so T07 has no low reading and sends nothing."
            } else if lines("T12") > 1 {
                "A turbine sends one line, with the number of its low readings in it: first count, then send."
            } else if numbers(&got) == ["123", "191"] {
                "The numbers are right, and the words are not. A line looks like this: \"T12: 3 low readings\"."
            } else {
                "The limit is 200. T12 has 140, 165 and 90 kW, all three below it. T19 has 305 and 150, so one of the two."
            };
            return Err(differs(why, want, got));
        }
        trying("collect_alerts for three turbines and a limit of 150 kW");
        let got = collect_alerts(&logs, 150.0);
        if got != ["T12: 2 low readings"] {
            return Err(differs("The same logs with a limit of 150 kW: only two readings of T12 are below it.", ["T12: 2 low readings"], got));
        }
        // Twelve turbines, the last one first, each with another number of low readings. Neither in the order of the list nor in the order in which
        // the threads are ready are these lines sorted.
        let many: Vec<(String, Vec<f64>)> = (1..=12).rev().map(|n| (format!("T{n:02}"), vec![100.0; n])).collect();
        let want: Vec<String> = (1..=12).map(|n| format!("T{n:02}: {n} low readings")).collect();
        trying("collect_alerts for twelve turbines, from T12 down to T01");
        let got = collect_alerts(&many, 200.0);
        if got != want {
            let why = if sorted(&got) == want { not_sorted } else { "Twelve turbines, from T12 down to T01, and each has as many low readings as its number says." };
            return Err(differs(why, want, got));
        }
        trying("collect_alerts without any turbine");
        let got = collect_alerts(&[], 200.0);
        if !got.is_empty() {
            return Err(differs("Without any turbine there is no alert.", Vec::<String>::new(), got));
        }
        if started < 3 {
            return Err(differs("The alerts are right, but each turbine's readings should be counted on a thread of its own.", "3 threads", format!("{started} threads")));
        }
        Ok("Many senders, one receiver: the threads talked over a channel.".into())
    });
}
