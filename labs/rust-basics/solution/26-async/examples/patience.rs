// Chapter 26, a worked example: how long are you willing to wait?  cargo run --example patience
use std::time::{Duration, Instant};

use tokio::time::{sleep, timeout};

/// The price of a blade bolt, after a wait (made up).
async fn price(wait_ms: u64) -> u32 {
    sleep(Duration::from_millis(wait_ms)).await;
    45
}

#[tokio::main]
async fn main() {
    let limit = Duration::from_millis(250);
    for wait_ms in [100, 5_000] {
        let start = Instant::now();
        match timeout(limit, price(wait_ms)).await {
            Ok(rupees) => println!("{rupees} rupees, after {} ms", start.elapsed().as_millis()),
            Err(_) => println!("no price within {} ms, so we move on after {} ms", limit.as_millis(), start.elapsed().as_millis()),
        }
    }
}
