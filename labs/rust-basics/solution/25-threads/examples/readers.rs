// Chapter 25, a worked example: eight threads that only read, with a Mutex and with an RwLock.  cargo run --example readers
use std::sync::{Mutex, RwLock};
use std::thread;
use std::time::{Duration, Instant};

fn main() {
    let limit = Mutex::new(25.0);
    let start = Instant::now();
    thread::scope(|s| {
        for _ in 0..8 {
            s.spawn(|| {
                let seen = limit.lock().unwrap(); // a guard with a name lives until the end of its block
                thread::sleep(Duration::from_millis(50)); // slow work that needs the limit all the time
                assert_eq!(*seen, 25.0);
            });
        }
    });
    println!("Mutex:  {} ms", start.elapsed().as_millis());

    let limit = RwLock::new(25.0);
    let start = Instant::now();
    thread::scope(|s| {
        for _ in 0..8 {
            s.spawn(|| {
                let seen = limit.read().unwrap();
                thread::sleep(Duration::from_millis(50));
                assert_eq!(*seen, 25.0);
            });
        }
    });
    println!("RwLock: {} ms", start.elapsed().as_millis());

    *limit.write().unwrap() = 24.0;
    println!("the new limit is {} m/s", limit.read().unwrap());
}
