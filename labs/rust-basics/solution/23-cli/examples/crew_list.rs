// Chapter 23, a worked example: a CSV file, read row by row into structs.  cargo run --example crew_list
use anyhow::Context;
use serde::Deserialize;

#[derive(Debug, Deserialize)]
struct Shift {
    name: String,
    day: String,
    hours: u32,
}

fn main() -> anyhow::Result<()> {
    let path = "data/crew.csv";
    let mut reader = csv::Reader::from_path(path).with_context(|| format!("no crew list at {path}"))?;
    let mut total = 0;
    for row in reader.deserialize() {
        let shift: Shift = row.with_context(|| format!("a shift in {path} is broken"))?;
        println!("{} works {} hours on {}", shift.name, shift.hours, shift.day);
        total += shift.hours;
    }
    println!("{total} hours together");
    Ok(())
}
