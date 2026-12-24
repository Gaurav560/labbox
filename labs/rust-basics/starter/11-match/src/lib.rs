//! Chapter 11: pattern matching with match, if let and let else.

/// One line of a turbine's log, as one value with named fields.
#[derive(Debug, Clone, PartialEq)]
pub struct Reading {
    pub turbine: String,
    pub time: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}

/// What a turbine is doing (chapter 10).
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Status {
    Calm,
    Generating { kw: f64 },
    StormStop,
    Fault(u16),
}

/// A sentence for the control room. Fault codes 500 to 599 are urgent: they mean the crew must go now.
pub fn describe(status: &Status) -> String {
    match status {
        Status::Calm => "waiting for wind".to_string(),
        Status::StormStop => "stopped for the storm".to_string(),
        // TODO (task describe_status): replace the last arm with four: full power (from 2,500 kW), generating, an
        //   urgent fault (500 to 599), any other fault. The lesson has the exact sentences.
        other => todo!("a sentence for {other:?}"),
    }
}

/// A log line as a Reading, or None if the line is broken (wrong number of fields, or a number that is not one).
pub fn parse_line(line: &str) -> Option<Reading> {
    let parts: Vec<&str> = line.split(',').collect();
    let [turbine, time, wind, power] = parts[..] else {
        return None;
    };
    // TODO (task parse_line): the line has four fields now, all of them text. Leave with None when wind or power is not
    //   a number; otherwise return the whole Reading.
    todo!("a Reading for {turbine} at {time} from wind {wind:?} and power {power:?}")
}
