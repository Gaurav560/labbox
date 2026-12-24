//! Chapter 7: borrowing. A reference lets a function use a value without taking it.

/// The average of a log of power readings in kW (0.0 for an empty log). Borrows the log: the caller keeps it.
pub fn average_power(log: &Vec<f64>) -> f64 {
    if log.is_empty() {
        return 0.0;
    }
    // TODO (task average_power): give back the average of the readings. The log is only lent to you, for reading.
    todo!("the average of {log:?}")
}

/// Caps every reading above max_kw at max_kw, in place: a meter glitch can report more than a turbine can make.
pub fn cap_readings(log: &mut Vec<f64>, max_kw: f64) {
    // TODO (task cap_readings): turn every reading that is too high into max_kw, in the caller's own log.
    todo!("no reading of {log:?} above {max_kw}")
}
