// Chapter 12, a worked example: a program in two files.  cargo run --example harbour
mod boat; // the code of this module is in the file boat.rs

use boat::{Boat, has_room};

fn main() {
    let eagle = Boat { name: "Sea Eagle".to_string(), seats: 12 };
    println!("room for 10 on the {}? {}", eagle.name, has_room(&eagle, 10));
}
