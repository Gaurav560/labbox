//! Chapter 2: variables, mutability, constants and shadowing.

/// One turbine's rated power: the most it can make, in kilowatts.
pub const RATED_POWER_KW: u32 = 2_500;

/// The farm's capacity in megawatts, for a number of turbines.
pub fn capacity_mw(turbines: u32) -> u32 {
    // TODO (task capacity_mw): give back the capacity in whole megawatts. Every turbine is rated at RATED_POWER_KW
    //   kilowatts, and one megawatt is 1_000 kilowatts.
    todo!("the capacity of {turbines} turbines")
}

/// A wind speed as the anemometer writes it, like "  12.5 m/s", as a number: 12.5.
pub fn wind_speed(text: &str) -> f64 {
    let speed = text.trim();
    // TODO (task wind_speed): the spaces around the text are gone now, but the unit m/s is still there. Shadow `speed`
    //   until only the number is left, turn it into an f64, and give it back.
    todo!("the number in {speed:?}")
}
