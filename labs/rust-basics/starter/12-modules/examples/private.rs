// Chapter 12, broken on purpose: a function behind a closed door.  cargo run --example private
mod boat {
    pub struct Boat {
        pub name: String,
        pub seats: u32,
    }

    /// Is there room for this many people?
    fn has_room(boat: &Boat, people: u32) -> bool {
        people <= boat.seats
    }
}

fn main() {
    let eagle = boat::Boat { name: "Sea Eagle".to_string(), seats: 12 };
    println!("room for 10 on the {}? {}", eagle.name, boat::has_room(&eagle, 10));
}
