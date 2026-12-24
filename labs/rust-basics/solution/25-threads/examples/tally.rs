// Chapter 25, a worked example: one tally that several threads change.  cargo run --example tally
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let tally = Arc::new(Mutex::new(0));
    let mut handles = Vec::new();
    for found in [3, 0, 5] {
        let tally = Arc::clone(&tally); // this thread's own pointer to the one tally
        handles.push(thread::spawn(move || {
            for _ in 0..found {
                *tally.lock().unwrap() += 1;
            }
        }));
    }
    for handle in handles {
        handle.join().unwrap();
    }
    println!("cracks found: {}", *tally.lock().unwrap());
}
