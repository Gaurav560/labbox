//! Chapter 25: threads. Many turbines at once, safely.

/// The sum of each log, every log on its own thread, results in the same order as the logs.
pub fn parallel_totals(logs: &[Vec<f64>]) -> Vec<f64> {
    // TODO (task scoped_threads): one thread for each log, all running at the same time, and their sums in the order of
    //   the logs.
    todo!("the totals of {} logs", logs.len())
}

/// One alert per turbine with readings below `low_kw`, like "T12: 3 low readings", sent back over a channel by
/// each turbine's thread, sorted.
pub fn collect_alerts(logs: &[(String, Vec<f64>)], low_kw: f64) -> Vec<String> {
    // TODO (task channel_alerts): the alerts of all turbines. Each turbine's readings are counted on a thread of its own.
    todo!("the alerts below {low_kw} kW from {} turbines", logs.len())
}
