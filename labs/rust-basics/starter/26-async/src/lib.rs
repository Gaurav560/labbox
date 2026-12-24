//! Chapter 26: async with Tokio. Waiting for 40 radios at once, without a thread for each.
use std::time::Duration;

use tokio::time::sleep;

/// How long a turbine's radio link takes to answer, in ms (made up: T31 is at the far end with a weak signal).
pub fn delay_ms(id: &str) -> u64 {
    if id == "T31" { 3_000 } else { 100 + id.bytes().map(u64::from).sum::<u64>() % 50 }
}

/// Asks one turbine for its power over the radio link (here, a pretend link that just waits).
pub async fn poll(id: String) -> (String, f64) {
    sleep(Duration::from_millis(delay_ms(&id))).await;
    let kw = 1_800.0 + (delay_ms(&id) % 7) as f64 * 100.0;
    (id, kw)
}

/// Asks every turbine at once and returns the answers sorted by id.
pub async fn poll_all(ids: &[&str]) -> Vec<(String, f64)> {
    // TODO (task concurrent_poll): this asks one turbine after another, so all the waits add up. Ask them all at the same
    //   time, and give the answers back sorted by id.
    let mut answers = Vec::new();
    for id in ids {
        answers.push(poll(id.to_string()).await);
    }
    answers
}

/// One turbine, but give up after `limit`.
pub async fn poll_with_timeout(id: &str, limit: Duration) -> Result<(String, f64), String> {
    // TODO (task with_timeout): this waits as long as the turbine takes. Give up after `limit`, and say so in the error.
    let _ = limit;
    Ok(poll(id.to_string()).await)
}
