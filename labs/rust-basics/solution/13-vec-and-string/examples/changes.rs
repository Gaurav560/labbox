// Chapter 13, a worked example: slide over a list two at a time.  Run it with:  cargo run --example changes
/// How much the wind changed from each reading to the next.
fn changes(winds: &[f64]) -> Vec<f64> {
    let mut changes = Vec::new();
    for pair in winds.windows(2) {
        changes.push(pair[1] - pair[0]);
    }
    changes
}

fn main() {
    println!("{:?}", changes(&[8.0, 9.5, 12.0, 10.0]));
    println!("{:?}", changes(&[8.0]));
}
