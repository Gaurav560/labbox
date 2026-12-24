// Chapter 21, a worked example: map and sum.  Run it with:  cargo run --example hours
/// One person's shift: a name, the length in hours, and whether it was at night.
struct Shift {
    name: String,
    hours: u32,
    night: bool,
}

fn main() {
    let shifts = [
        Shift { name: "Asha".to_string(), hours: 8, night: false },
        Shift { name: "Ravi".to_string(), hours: 10, night: true },
        Shift { name: "Nila".to_string(), hours: 7, night: true },
    ];

    let total: u32 = shifts.iter().map(|s| s.hours).sum();
    println!("{total} hours together");

    let average = shifts.iter().map(|s| s.hours as f64).sum::<f64>() / shifts.len() as f64;
    println!("{average:.1} hours on average");

    let nights = shifts.iter().filter(|s| s.night).count();
    println!("{nights} night shifts");

    let first = shifts.iter().find(|s| s.night);
    if let Some(s) = first {
        println!("the first one is {}'s", s.name);
    }
}
