// Chapter 4, a worked example: how much air does a rotor cover?  Run it with:  cargo run --example area
use std::f64::consts::PI;

/// The area one rotor sweeps, in square metres.
fn swept_area(blade_m: f64) -> f64 {
    PI * blade_m * blade_m
}

/// The area the rotors of several turbines sweep together, in square metres.
fn farm_area(turbines: f64, blade_m: f64) -> f64 {
    turbines * swept_area(blade_m)
}

fn main() {
    println!("one rotor with 50 m blades: {:.0} square metres", swept_area(50.0));
    println!("40 such rotors: {:.0} square metres", farm_area(40.0, 50.0));
}
