// Chapter 25, a worked example: three blades, inspected at the same time.  cargo run --example inspect
use std::thread;
use std::time::{Duration, Instant};

/// Counts the cracks (x) on a picture of a blade. A real inspection takes time, so this one takes 300 ms.
fn inspect(blade: &str) -> usize {
    thread::sleep(Duration::from_millis(300));
    blade.matches('x').count()
}

/// Starts all threads first, then waits for each of them.
fn together(blades: &[&str]) -> Vec<usize> {
    thread::scope(|s| {
        let mut handles = Vec::new();
        for blade in blades {
            handles.push(s.spawn(move || inspect(blade)));
        }
        let mut cracks = Vec::new();
        for handle in handles {
            cracks.push(handle.join().unwrap());
        }
        cracks
    })
}

/// Waits for each thread before it starts the next one.
fn one_by_one(blades: &[&str]) -> Vec<usize> {
    thread::scope(|s| {
        let mut cracks = Vec::new();
        for blade in blades {
            let handle = s.spawn(move || inspect(blade));
            cracks.push(handle.join().unwrap());
        }
        cracks
    })
}

fn main() {
    let blades = ["--x----", "-------", "x--x--x"];
    let start = Instant::now();
    println!("together:   {:?} after {} ms", together(&blades), start.elapsed().as_millis());
    let start = Instant::now();
    println!("one by one: {:?} after {} ms", one_by_one(&blades), start.elapsed().as_millis());
}
