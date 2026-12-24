// Chapter 25, a worked example: three crews report over a channel.  cargo run --example reports
use std::sync::mpsc;
use std::thread;

fn main() {
    let (tx, rx) = mpsc::channel();
    thread::scope(|s| {
        for crew in ["North", "South", "East"] {
            let tx = tx.clone(); // this thread's own sender
            s.spawn(move || {
                let report = format!("{crew} crew is ready");
                tx.send(report).unwrap();
            });
        }
    });
    drop(tx); // the first sender is not needed any more
    for report in rx {
        println!("{report}");
    }
    println!("nobody can send any more");
}
