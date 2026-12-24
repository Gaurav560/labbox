// Chapter 16, a worked example: anyhow and context.  Run it with:  cargo run --example limit
use std::fs;

use anyhow::Context;

/// The power limit from a file that holds one number.
fn read_limit(path: &str) -> anyhow::Result<f64> {
    let text = fs::read_to_string(path).with_context(|| format!("no limit in {path}"))?;
    let limit = text.trim().parse::<f64>().with_context(|| format!("{path} should hold one number"))?;
    Ok(limit)
}

fn main() -> anyhow::Result<()> {
    println!("{} kW", read_limit("data/limit.txt")?);
    println!("{} kW", read_limit("data/t07.log")?);
    println!("this line is never reached");
    Ok(())
}
