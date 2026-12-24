// Chapter 8, a worked example: a slice that cuts a character in half.  Run it with:  cargo run --example boundary
fn main() {
    let price = "₹4.20";
    println!("{}", &price[..1]);
}
