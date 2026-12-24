// Chapter 5, a worked example: which crew works at an hour of the day?  Run it with:  cargo run --example shifts
fn crew_at(hour: u32) -> &'static str {
    if hour < 6 {
        "night crew"
    } else if hour < 14 {
        "morning crew"
    } else if hour < 22 {
        "evening crew"
    } else {
        "night crew"
    }
}

fn main() {
    for hour in [5, 6, 13, 14, 22] {
        println!("{hour:>2}:00  {}", crew_at(hour));
    }
}
