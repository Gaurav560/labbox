//! Chapter 4: functions, parameters, return values, and expressions.
use std::f64::consts::PI;

/// How fast the tip of a blade moves, in metres per second.
pub fn tip_speed(rotor_rpm: f64, blade_m: f64) -> f64 {
    // TODO (task tip_speed): give back metres per second. In one turn the tip goes once around a circle, and the blade
    //   is the radius of that circle. The rotor makes rotor_rpm turns in a minute.
    todo!("the tip speed at {rotor_rpm} rpm with {blade_m} m blades, with PI = {PI:.2}")
}

/// The most energy a turbine could make running at full power for some hours, in MWh.
pub fn max_energy_mwh(rated_kw: f64, hours: f64) -> f64 {
    rated_kw * hours / 1_000.0
}

/// Capacity factor: the energy made, as a percentage of the most that could have been made.
pub fn capacity_factor(energy_mwh: f64, rated_kw: f64, hours: f64) -> f64 {
    // TODO (task capacity_factor): compare the energy made with the most that was possible, in percent. The function
    //   above already knows the most.
    todo!("the capacity factor for {energy_mwh} MWh in {hours} hours at {rated_kw} kW")
}
