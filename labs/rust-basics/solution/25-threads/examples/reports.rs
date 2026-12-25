// Chapter 25, a worked example: two inspectors report every crack at once.  cargo run --example reports
use std::sync::mpsc::{self, Sender};
use std::thread;
use std::time::{Duration, Instant};

/// Walks along a blade, 100 ms for each meter, and reports every crack (x) in the moment when it is found.
fn walk(name: &str, blade: &str, tx: Sender<String>) {
    for (meter, sign) in blade.chars().enumerate() {
        thread::sleep(Duration::from_millis(100));
        if sign == 'x' {
            tx.send(format!("{name} found a crack at meter {meter}")).unwrap();
        }
    }
}

fn main() {
    let start = Instant::now();
    let (tx, rx) = mpsc::channel();
    let ravis_tx = tx.clone();
    thread::scope(|s| {
        s.spawn(move || walk("Asha", "-x---x-", tx));
        s.spawn(move || walk("Ravi", "---x---", ravis_tx));
        for report in rx {
            println!("after {} ms: {report}", start.elapsed().as_millis());
        }
        println!("after {} ms: nobody can send any more", start.elapsed().as_millis());
    });
}
