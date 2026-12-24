// Chapter 4, a worked example: one semicolon too many. It does not compile, on purpose.
// Run it with:  cargo run --example semicolon
use std::f64::consts::PI;

fn swept_area(blade_m: f64) -> f64 {
    PI * blade_m * blade_m;
}

fn main() {
    println!("{:.0} square metres", swept_area(50.0));
}
