// Chapter 3, a worked example: a counter that is too small.  Run it with:  cargo run --example overflow
fn main() {
    // The number comes out of a text, so the compiler cannot know it in advance.
    let faults: u8 = "250".parse().unwrap();
    let faults = faults + 10;
    println!("faults: {faults}");
}
