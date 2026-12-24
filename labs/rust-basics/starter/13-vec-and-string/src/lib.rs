//! Chapter 13: vectors and strings in depth.

/// The average of every `window` readings in a row, sliding one reading at a time. Smooths out gusts.
/// [10, 20, 30, 40] with a window of 2 gives [15, 25, 35].
pub fn moving_average(log: &[f64], window: usize) -> Vec<f64> {
    // TODO (task moving_average): one average for every run of `window` readings, in the order of the log.
    todo!("the averages of {log:?}, {window} readings at a time")
}

/// A list of turbine ids as a sentence: ["T07"] is "T07", ["T07", "T12"] is "T07 and T12",
/// ["T07", "T12", "T31"] is "T07, T12 and T31", and an empty list is "no turbines".
pub fn as_sentence(ids: &[&str]) -> String {
    match ids {
        [] => "no turbines".to_string(),
        [only] => only.to_string(),
        [rest @ .., last] => {
            // TODO (task as_sentence): two ids or more. The ids of `rest` with commas between them, then "and" and the last.
            todo!("a sentence from {rest:?} and {last}")
        }
    }
}
