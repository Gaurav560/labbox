// Chapter 6, a worked example: a value used after it was given away. It does not compile, on purpose.
// Run it with:  cargo run --example moved      (after the first task: until then nothing in this chapter builds)
fn main() {
    let site = String::from("Kutch Coast");
    let label = site;
    println!("{site}: {label}");
}
