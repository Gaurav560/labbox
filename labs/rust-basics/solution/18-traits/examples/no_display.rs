// Chapter 18: this program is broken on purpose. Shift can be printed with {:?}, but not with {}.
#[derive(Debug)]
struct Shift {
    name: String,
    from: u32,
    to: u32,
}

fn main() {
    let early = Shift { name: "Asha".to_string(), from: 6, to: 14 };
    println!("{early:?}");
    println!("{early}");
}
