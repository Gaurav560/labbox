// Chapter 7, a worked example: reading and changing at the same time. It does not compile, on purpose.
// Run it with:  cargo run --example conflict
fn main() {
    let mut log = vec![2100.0, 2250.0];
    let first = &log[0];
    log.push(1980.0);
    println!("first reading: {first}");
    println!("{log:?}");
}
