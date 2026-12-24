// Chapter 8, a worked example: parts of a text and of a list, without copying.  Run it with:  cargo run --example parts
/// The unit in a text like "12.4 m/s". A text without a space has no unit.
fn unit(text: &str) -> &str {
    match text.find(' ') {
        Some(space) => &text[space + 1..],
        None => "",
    }
}

/// The readings after the first hour. There are six in an hour, so the first six are left out.
fn after_first_hour(readings: &[f64]) -> &[f64] {
    let start = readings.len().min(6);
    &readings[start..]
}

fn main() {
    println!("{:?} {:?} {:?}", unit("12.4 m/s"), unit("2100 kW"), unit("2100"));

    let day = vec![60.0, 75.0, 90.0, 110.0, 130.0, 150.0, 175.0, 200.0];
    println!("{:?}", after_first_hour(&day));
    println!("{:?}", after_first_hour(&day[..4]));
}
