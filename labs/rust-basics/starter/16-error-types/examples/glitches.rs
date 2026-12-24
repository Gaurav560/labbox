// Chapter 16: react to one kind of error. It compiles once task error_enum is done.
use std::fs;

use ch16_error_types::{parse_reading, ReadingError};

fn main() -> anyhow::Result<()> {
    let text = fs::read_to_string("data/t12.log")?;
    let mut good = 0;
    let mut glitches = 0;
    for line in text.lines() {
        match parse_reading(line) {
            Ok(_) => good += 1,
            Err(ReadingError::TooMuchPower { .. }) => glitches += 1, // skip it, and count it
            Err(other) => return Err(other.into()),                  // everything else stops the program
        }
    }
    println!("{good} good readings, {glitches} glitch skipped");
    Ok(())
}
