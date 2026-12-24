// Chapter 13, a worked example: build a text piece by piece.  Run it with:  cargo run --example route
/// The crew's stops in order: "1 T07 > 2 T12 > 3 T31".
fn route(stops: &[&str]) -> String {
    let mut text = String::new();
    for (i, stop) in stops.iter().enumerate() {
        if i > 0 {
            text.push_str(" > ");
        }
        text += &format!("{} {stop}", i + 1);
    }
    text
}

fn main() {
    println!("{}", route(&["T07", "T12", "T31"]));
    println!("{}", route(&["T40"]));
}
