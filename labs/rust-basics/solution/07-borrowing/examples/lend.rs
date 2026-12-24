// Chapter 7, a worked example: a list lent out for reading, then for changing.  Run it with:  cargo run --example lend
/// How many percent of the wind speeds are above a limit. Only reads the list.
fn percent_above(winds: &Vec<f64>, limit: f64) -> f64 {
    let mut above = 0.0;
    for wind in winds {
        if *wind > limit {
            above += 1.0;
        }
    }
    above / winds.len() as f64 * 100.0
}

/// Adds the same amount to every wind speed, in the caller's own list.
fn correct(winds: &mut Vec<f64>, offset: f64) {
    for wind in winds.iter_mut() {
        *wind += offset;
    }
}

fn main() {
    let mut winds = vec![11.6, 12.5, 13.0, 9.0];
    println!("above 12 m/s: {} %", percent_above(&winds, 12.0));

    correct(&mut winds, 0.5); // this anemometer shows half a metre too little
    println!("corrected: {winds:?}");
    println!("above 12 m/s: {} %", percent_above(&winds, 12.0));
}
