//! Chapter 27: speed. Parsing a quarter of a year of logs, without copying a single field.
use std::collections::HashMap;

/// "T07,2026-11-24 10:10,12.4,2100" gives Some(("T07", 2100.0)): the turbine is a slice of the line.
pub fn turbine_and_power(line: &str) -> Option<(&str, f64)> {
    // TODO (task fast_parse): the text before the first comma, and the text after the last comma as a number. Copy
    //   nothing. A line without commas, or with a power that is no number, gives None.
    todo!("the turbine and the power in {line:?}")
}

/// Energy per turbine in kWh (ten minutes a reading). The keys borrow from the text: no String per line.
pub fn energy_by_turbine(text: &str) -> HashMap<&str, f64> {
    // TODO (task borrowed_keys): add up the energy of every line that `turbine_and_power` can read, for each turbine. The
    //   keys of the map are slices of the text.
    todo!("the energy of each turbine in a text of {} bytes", text.len())
}
