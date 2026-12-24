// Chapter 18: a trait that asks for another trait first.  Run it with:  cargo run --example supertrait
use std::fmt;

/// Only a type that can be printed with {} may have this trait.
trait Notice: fmt::Display {
    fn notice(&self) -> String {
        format!("*** {self} ***")
    }
}

struct Boat {
    seats: u32,
}

impl fmt::Display for Boat {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "the boat with {} seats", self.seats)
    }
}

impl Notice for Boat {}

fn main() {
    println!("{}", Boat { seats: 12 }.notice());
}
