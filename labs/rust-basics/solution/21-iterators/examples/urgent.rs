// Chapter 21, a worked example: filter, map and collect.  Run it with:  cargo run --example urgent
/// A fault: which turbine reported it, and its code. Codes from 500 to 599 are urgent.
struct Fault {
    turbine: String,
    code: u16,
}

/// The turbines with an urgent fault, in the order of the list.
fn urgent(faults: &[Fault]) -> Vec<&str> {
    faults
        .iter()
        .filter(|f| f.code >= 500 && f.code < 600)
        .map(|f| f.turbine.as_str())
        .collect()
}

fn main() {
    let faults = [
        Fault { turbine: "T07".to_string(), code: 512 },
        Fault { turbine: "T12".to_string(), code: 204 },
        Fault { turbine: "T31".to_string(), code: 530 },
    ];
    println!("{:?}", urgent(&faults));
}
