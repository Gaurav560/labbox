//! Chapter 25: threads. Many turbines at once, safely.
use std::sync::mpsc;
use std::thread;

/// The sum of each log, every log on its own thread, results in the same order as the logs.
pub fn parallel_totals(logs: &[Vec<f64>]) -> Vec<f64> {
    // TODO (task scoped_threads): one thread for each log, all running at the same time, and their sums in the order of
    //   the logs.
    todo!("the totals of {} logs", logs.len())
}

/// One alert per turbine with readings below `low_kw`, like "T12: 3 low readings", sent back over a channel by
/// each turbine's thread, sorted.
pub fn collect_alerts(logs: &[(String, Vec<f64>)], low_kw: f64) -> Vec<String> {
    let (tx, rx) = mpsc::channel();
    thread::scope(|s| {
        for (id, log) in logs {
            let tx = tx.clone();
            // TODO (task channel_alerts): a thread for this turbine, which counts the readings below low_kw and sends one
            //   line if there are any. The next line only says "not used yet" to the compiler: remove it.
            let _ = (s, tx, id, log, low_kw);
            todo!("a thread for {id}")
        }
    });
    drop(tx);
    let mut alerts: Vec<String> = rx.iter().collect();
    alerts.sort();
    alerts
}
