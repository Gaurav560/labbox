// Chapter 26, a worked example: a long calculation next to a task that waits.  cargo run --example busy
use std::time::{Duration, Instant};

use tokio::task::spawn_blocking;
use tokio::time::sleep;

/// A calculation that keeps its thread busy for 600 ms and never waits (made up).
fn yearly_report() -> u64 {
    let start = Instant::now();
    let mut steps = 0;
    while start.elapsed() < Duration::from_millis(600) {
        steps += 1;
    }
    steps
}

/// Asks a radio that answers after 100 ms, and gives back how long it really took.
async fn radio() -> u128 {
    let start = Instant::now();
    sleep(Duration::from_millis(100)).await;
    start.elapsed().as_millis()
}

#[tokio::main(flavor = "current_thread")] // one thread for everything, so that the trouble shows at once
async fn main() {
    let answer = tokio::spawn(radio());
    sleep(Duration::from_millis(10)).await; // the question is on its way
    yearly_report();
    println!("in the async code: {} ms for an answer", answer.await.unwrap());

    let answer = tokio::spawn(radio());
    let report = spawn_blocking(yearly_report);
    println!("spawn_blocking:    {} ms for an answer", answer.await.unwrap());
    report.await.unwrap();
}
