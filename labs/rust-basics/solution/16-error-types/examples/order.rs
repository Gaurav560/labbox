// Chapter 16, a worked example: an error enum with thiserror.  Run it with:  cargo run --example order
use thiserror::Error;

/// Everything that can be wrong with an order for spare parts.
#[derive(Debug, Error, PartialEq)]
enum OrderError {
    #[error("there is no part called {name:?}")]
    UnknownPart { name: String },
    #[error("{wanted} pieces are too many, {left} are left")]
    NotEnough { wanted: u32, left: u32 },
}

/// Takes pieces from the store and says how many are left.
fn order(name: &str, wanted: u32) -> Result<u32, OrderError> {
    let left = match name {
        "fuse" => 12,
        "fan belt" => 2,
        _ => return Err(OrderError::UnknownPart { name: name.to_string() }),
    };
    if wanted > left {
        return Err(OrderError::NotEnough { wanted, left });
    }
    Ok(left - wanted)
}

fn main() {
    for (name, wanted) in [("fuse", 4), ("fan belt", 3), ("rotor", 1)] {
        match order(name, wanted) {
            Ok(left) => println!("{name}: done, {left} left"),
            Err(why) => println!("{name}: {why}"),
        }
    }

    // a program can also react to one kind of error
    if let Err(OrderError::NotEnough { wanted, left }) = order("fan belt", 3) {
        println!("ask the factory for {} more", wanted - left);
    }
}
