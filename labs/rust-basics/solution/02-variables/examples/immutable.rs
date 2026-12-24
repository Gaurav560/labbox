// Chapter 2, a worked example: this program does not compile, on purpose. Read the error, then repair it.
// Run it with:  cargo run --example immutable
fn main() {
    let online = 40;
    online -= 3; // three turbines stopped for maintenance
    println!("Online now: {online}");
}
