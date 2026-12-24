//! Chapter 3: Rust's basic types: integers, floats, booleans, characters, tuples and arrays.

/// Energy in kilowatt-hours made at a steady power (kW) for some minutes.
pub fn energy_kwh(power_kw: u32, minutes: u32) -> f64 {
    // TODO (task energy_kwh): give back the energy, fractions included. Energy is power times time, and the time has
    //   to be in hours.
    todo!("the energy of {power_kw} kW in {minutes} minutes")
}

/// One reading as text, from a (turbine number, wind speed in m/s, power in kW) tuple:
/// (7, 12.43, 2100) becomes "T07: 12.4 m/s, 2100 kW".
pub fn describe(reading: (u8, f64, u32)) -> String {
    // TODO (task describe): give each part of the tuple a name, then build the text: the turbine number with two digits,
    //   the wind with one decimal.
    todo!("the text for {reading:?}")
}
