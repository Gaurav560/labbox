// Chapter 2, a worked example: how many hours do the readings of one turbine cover?
// Run it with:  cargo run --example hours
const MINUTES_PER_READING: u32 = 10;
const MINUTES_PER_HOUR: u32 = 60;

fn hours_covered(readings: u32) -> u32 {
    readings * MINUTES_PER_READING / MINUTES_PER_HOUR
}

fn main() {
    println!("144 readings cover {} hours", hours_covered(144));
}
