// Chapter 2, a worked example: a rotor speed out of a text, one step at a time.  Run it with:  cargo run --example rotor
fn main() {
    let rotor = "  14 rpm "; // text, with spaces around it
    println!("{rotor:?}");
    let rotor = rotor.trim(); // the outer spaces are gone
    println!("{rotor:?}");
    let rotor = rotor.trim_end_matches("rpm"); // the unit is gone, one space is left
    println!("{rotor:?}");
    let rotor = rotor.trim();
    println!("{rotor:?}");
    let rotor: u32 = rotor.parse().unwrap(); // a number now
    println!("{rotor:?}");
}
