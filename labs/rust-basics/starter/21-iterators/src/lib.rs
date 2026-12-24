//! Chapter 21: iterators. Chains of small steps that compile to tight loops.

#[derive(Debug, Clone, PartialEq)]
pub struct Reading {
    pub turbine: String,
    pub wind_ms: f64,
    pub power_kw: f64,
}

impl Reading {
    pub fn new(turbine: &str, wind_ms: f64, power_kw: f64) -> Reading {
        Reading { turbine: turbine.to_string(), wind_ms, power_kw }
    }
}

/// Energy in MWh, if each reading held for ten minutes.
pub fn total_energy_mwh(readings: &[Reading]) -> f64 {
    // TODO (task total_energy): the energy of all readings together, as one chain without a counter.
    todo!("the energy of {} readings", readings.len())
}

/// The ids of the readings that make less than 2,000 kW (80% of full power) in winds from 12 to below 25 m/s, in order.
pub fn weak_in_strong_wind(readings: &[Reading]) -> Vec<&str> {
    // TODO (task weak_turbines): keep the readings with strong wind and little power, and collect their ids.
    todo!("the weak ones of {} readings", readings.len())
}

/// The same total, with a plain loop: for the speed comparison in main.rs.
pub fn total_energy_loop(readings: &[Reading]) -> f64 {
    let mut total = 0.0;
    for i in 0..readings.len() {
        total += readings[i].power_kw * 10.0 / 60.0;
    }
    total / 1_000.0
}
