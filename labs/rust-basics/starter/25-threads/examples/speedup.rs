// Chapter 25: the same work on one thread and on 40.  cargo run --release --example speedup   (add  -- 30  for 30 times the work)
use std::thread;
use std::time::Instant;

/// The expected power for every wind speed of a year, added up: real work for a thread. It is done `times` times.
fn check(log: &[f64], times: u32) -> f64 {
    let mut total = 0.0;
    for _ in 0..times {
        total += log.iter().map(|w| if *w < 3.0 || *w >= 25.0 { 0.0 } else { 2500.0 * ((w - 3.0) / 9.0).min(1.0).powf(3.0).sqrt().powi(2) }).sum::<f64>();
    }
    total / times as f64
}

fn main() {
    let times: u32 = std::env::args().nth(1).and_then(|n| n.parse().ok()).unwrap_or(1);
    println!("this machine has {} CPU threads", thread::available_parallelism().map(|n| n.get()).unwrap_or(1));
    // 40 turbines, a year of wind each (one reading every ten minutes)
    let logs: Vec<Vec<f64>> = (0..40).map(|t| (0..52_560).map(|i| ((i * 7 + t * 13) % 280) as f64 / 10.0).collect()).collect();

    let start = Instant::now();
    let total: f64 = logs.iter().map(|log| check(log, times)).sum();
    println!("one thread: {total:.0} kW expected in total, {:.1} ms", start.elapsed().as_secs_f64() * 1000.0);

    let start = Instant::now();
    let total: f64 = thread::scope(|s| {
        let handles: Vec<_> = logs.iter().map(|log| s.spawn(move || check(log, times))).collect();
        handles.into_iter().map(|h| h.join().unwrap()).sum()
    });
    println!("40 threads: {total:.0} kW expected in total, {:.1} ms", start.elapsed().as_secs_f64() * 1000.0);
}
