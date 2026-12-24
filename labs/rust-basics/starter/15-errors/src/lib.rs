//! Chapter 15: errors you can handle, with Result and the ? operator.

#[derive(Debug, Clone, PartialEq)]
pub struct Reading {
    pub turbine: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}

/// One field as a number, or an error message that says which field and what it contained.
pub fn number(field: &str, what: &str) -> Result<f64, String> {
    // TODO (task number): the number in the field, or a message that names the field and shows its text.
    todo!("the {what} in {field:?}")
}

/// A log line "T07,time,wind,kW" as a Reading, or an error message that says exactly what is wrong.
pub fn parse_reading(line: &str) -> Result<Reading, String> {
    let parts: Vec<&str> = line.split(',').collect();
    if parts.len() != 4 {
        return Err(format!("expected 4 fields, found {}", parts.len()));
    }
    // TODO (task parse_reading): there are four fields now. Return the Reading, or pass on the first error that
    //   `number` gives for the wind or the power.
    todo!("a Reading from {parts:?}")
}
