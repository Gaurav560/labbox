// Chapter 15, a worked example: pass errors up with ?.  Run it with:  cargo run --example clock
/// A text as a whole number below a limit, or a message that says what is wrong with it.
fn below(limit: u32, text: &str) -> Result<u32, String> {
    match text.parse::<u32>() {
        Ok(value) if value < limit => Ok(value),
        Ok(value) => Err(format!("{value} is too big, the limit is {limit}")),
        Err(_) => Err(format!("this is not a whole number: {text:?}")),
    }
}

/// The minutes since midnight of a time like "10:20".
fn since_midnight(time: &str) -> Result<u32, String> {
    let parts: Vec<&str> = time.split(':').collect();
    let [hours, minutes] = parts[..] else {
        return Err(format!("a time looks like 10:20, not like {time:?}"));
    };
    let hours = below(24, hours)?;
    let minutes = below(60, minutes)?;
    Ok(hours * 60 + minutes)
}

fn main() {
    for time in ["10:20", "10:75", "25:75", "10"] {
        println!("{time}: {:?}", since_midnight(time));
    }
}
