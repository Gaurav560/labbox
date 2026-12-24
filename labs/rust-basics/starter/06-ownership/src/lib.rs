//! Chapter 6: ownership. Every value has one owner; giving it away is a move.

/// Two copies of a turbine's power log: one to keep working with, one as a backup.
pub fn with_backup(log: Vec<f64>) -> (Vec<f64>, Vec<f64>) {
    // TODO (task fix_moved_value): this does not compile. Run `cargo check`, read why, and make the two logs separate.
    let backup = log;
    (log, backup)
}

/// Takes ownership of the log, adds one reading in kW, and gives the log back.
pub fn add_reading(log: Vec<f64>, kw: f64) -> Vec<f64> {
    // TODO (task add_reading): put kw at the end of the log, then give the log back to the caller.
    todo!("a log of {} readings, plus {kw} kW", log.len())
}
