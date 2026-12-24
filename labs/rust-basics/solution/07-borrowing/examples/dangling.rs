// Chapter 7, a worked example: a reference to something that is gone. It does not compile, on purpose.
// Run it with:  cargo run --example dangling
fn latest() -> &Vec<f64> {
    let log = vec![2100.0, 2250.0];
    &log
}

fn main() {
    println!("{:?}", latest());
}
