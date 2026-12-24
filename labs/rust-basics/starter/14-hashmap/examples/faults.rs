// Chapter 14, a worked example: count the faults of each turbine.  Run it with:  cargo run --example faults
use std::collections::HashMap;

fn main() {
    let faults = ["T07", "T12", "T07", "T31", "T07", "T12"];

    let mut counts: HashMap<String, u32> = HashMap::new();
    for turbine in faults {
        *counts.entry(turbine.to_string()).or_insert(0) += 1;
    }

    println!("T07 had {} faults", counts["T07"]);
    println!("get T12: {:?}, get T40: {:?}", counts.get("T12"), counts.get("T40"));
    println!("{} turbines had a fault", counts.len());

    counts.insert("T07".to_string(), 0);
    println!("after the repair, T07 has {}", counts["T07"]);
}
