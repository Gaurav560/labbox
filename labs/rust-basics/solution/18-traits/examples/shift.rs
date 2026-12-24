// Chapter 18, a worked example: print your own type with {}.  Run it with:  cargo run --example shift
use std::fmt;

/// One person's shift, from one full hour to another.
struct Shift {
    name: String,
    from: u32,
    to: u32,
}

impl fmt::Display for Shift {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}, {:02}:00 to {:02}:00", self.name, self.from, self.to)
    }
}

fn main() {
    let early = Shift { name: "Asha".to_string(), from: 6, to: 14 };
    println!("{early}");

    let label = early.to_string();
    println!("as a String it has {} characters", label.len());
}
