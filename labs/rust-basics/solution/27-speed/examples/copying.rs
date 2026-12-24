// Chapter 27: the job of this chapter, done by copying every field.  cargo run --release --example copying
// It reads the file that  cargo run --release  makes, so run that first.
use std::collections::HashMap;
use std::fs;
use std::time::Instant;

fn energy_by_turbine(text: &str) -> HashMap<String, f64> {
    let mut totals = HashMap::new();
    for line in text.lines() {
        let fields: Vec<String> = line.split(',').map(|field| field.to_string()).collect();
        let Ok(kw) = fields[3].parse::<f64>() else { continue };
        *totals.entry(fields[0].clone()).or_insert(0.0) += kw * 10.0 / 60.0;
    }
    totals
}

fn main() -> std::io::Result<()> {
    let start = Instant::now();
    let text = fs::read_to_string("data/quarter.log")?;
    let totals = energy_by_turbine(&text);
    let elapsed = start.elapsed();
    println!("T07: {:.0} kWh", totals["T07"]);
    println!("read and totalled in {:.1} ms", elapsed.as_secs_f64() * 1000.0);
    Ok(())
}
