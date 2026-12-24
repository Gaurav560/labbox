// Chapter 10, a worked example: functions that may have no answer.  Run it with:  cargo run --example maybe
/// The newest reading of a log, or None when there is none yet.
fn newest(log: &[f64]) -> Option<f64> {
    if log.is_empty() {
        return None;
    }
    Some(log[log.len() - 1])
}

/// The first reading above a limit, or None when no reading is.
fn first_above(log: &[f64], limit: f64) -> Option<f64> {
    for &kw in log {
        if kw > limit {
            return Some(kw);
        }
    }
    None
}

fn main() {
    let log = [1850.0, 2120.0, 2300.0, 1990.0];
    println!("newest: {:?}", newest(&log));
    println!("newest of nothing: {:?}", newest(&[]));
    println!("first above 2000: {:?}", first_above(&log, 2000.0));
    println!("first above 2500: {:?}", first_above(&log, 2500.0));
    println!("newest of nothing, or 0: {}", newest(&[]).unwrap_or(0.0));
}
