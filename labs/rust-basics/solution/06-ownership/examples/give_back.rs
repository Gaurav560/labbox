// Chapter 6, a worked example: a text moves into a function, changes there, and moves out again.
// Run it with:  cargo run --example give_back  (after the first task: until then nothing in this chapter builds)
fn with_unit(mut text: String) -> String {
    text.push_str(" kW");
    text
}

fn main() {
    let power = String::from("2400");
    let power = with_unit(power);
    println!("{power}");
}
