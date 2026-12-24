//! Chapter 16: your own error type with thiserror, and anyhow in the program that uses it.
use thiserror::Error;

#[derive(Debug, Clone, PartialEq)]
pub struct Reading {
    pub turbine: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}

/// Everything that can be wrong with one log line, as values a program can match on.
#[derive(Debug, Error, PartialEq)]
pub enum ReadingError {
    #[error("expected 4 fields, found {found}")]
    FieldCount { found: usize },
    #[error("{field} is not a number: {text:?}")]
    BadNumber { field: &'static str, text: String },
    // TODO (task error_enum): a third kind, TooMuchPower, for meter glitches. It carries the power as kw.
}

fn number(text: &str, field: &'static str) -> Result<f64, ReadingError> {
    text.trim().parse().map_err(|_| ReadingError::BadNumber { field, text: text.to_string() })
}

/// A log line "T07,time,wind,kW" as a Reading, or the exact ReadingError.
pub fn parse_reading(line: &str) -> Result<Reading, ReadingError> {
    let parts: Vec<&str> = line.split(',').collect();
    if parts.len() != 4 {
        return Err(ReadingError::FieldCount { found: parts.len() });
    }
    let wind_ms = number(parts[2], "wind speed")?;
    let power_kw = number(parts[3], "power")?;
    // TODO (task error_enum): no turbine makes more than 2,500 kW. Refuse such a reading with your new error.
    Ok(Reading { turbine: parts[0].to_string(), wind_ms, power_kw })
}

/// Every reading in a log file. Stops at the first problem, saying which file and which line.
pub fn load(path: &str) -> anyhow::Result<Vec<Reading>> {
    // TODO (task load_with_context): read the file and parse every line. Each error gets context: the file that cannot
    //   be read, or the file and the number of the line that is wrong.
    todo!("the readings of {path}")
}
