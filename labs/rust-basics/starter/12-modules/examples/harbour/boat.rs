//! The module `boat`. The file is the module: there is no `mod boat { ... }` around the code.

pub struct Boat {
    pub name: String,
    pub seats: u32,
}

/// Is there room for this many people?
pub fn has_room(boat: &Boat, people: u32) -> bool {
    people <= boat.seats
}
