//! Chapter 10: enums and Option.

/// What a turbine is doing. Each variant can carry its own data.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Status {
    Calm,
    Generating { kw: f64 },
    StormStop,
    Fault(u16),
}

/// The status of a turbine from its wind, its power, and its fault code if it reported one.
pub fn classify(wind_ms: f64, power_kw: f64, fault: Option<u16>) -> Status {
    // TODO (task classify): a turbine that reported a fault is in fault, whatever the wind. Without a fault, the wind
    //   decides which of the other three it is.
    todo!("the status at {wind_ms} m/s and {power_kw} kW with fault {fault:?}")
}

/// The highest reading in a log, or None for an empty log (there is no peak of nothing).
pub fn peak_power(log: &[f64]) -> Option<f64> {
    // TODO (task peak_power): find the largest reading. An empty log has none, and the caller must be able to see that.
    todo!("the peak of {log:?}")
}
