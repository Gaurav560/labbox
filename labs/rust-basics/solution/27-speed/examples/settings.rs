// Chapter 27, a worked example: cutting a text in two, without copying it.  cargo run --example settings
/// A line of a settings file: "low_kw = 200" gives Some(("low_kw", 200)). The name is a slice of the line.
fn setting(line: &str) -> Option<(&str, u32)> {
    let (name, value) = line.split_once('=')?;
    let value = value.trim().parse().ok()?;
    Some((name.trim(), value))
}

fn main() {
    println!("{:?}", setting("low_kw = 200"));
    println!("{:?}", setting("low_kw = many"));
    println!("{:?}", setting("low_kw"));

    let path = "data/2026/t07.log";
    println!("from the left:  {:?}", path.split_once('/'));
    println!("from the right: {:?}", path.rsplit_once('/'));
}
