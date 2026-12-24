// Chapter 15, a worked example: a function that can fail.  Run it with:  cargo run --example minute
/// The minute in a text like "20", or a message that says what is wrong with it.
fn minute(text: &str) -> Result<u32, String> {
    match text.parse::<u32>() {
        Ok(value) if value < 60 => Ok(value),
        Ok(value) => Err(format!("an hour has no minute {value}")),
        Err(_) => Err(format!("this is not a whole number: {text:?}")),
    }
}

fn main() {
    println!("{:?}", minute("20"));
    println!("{:?}", minute("75"));
    println!("{:?}", minute("2o"));

    match minute("75") {
        Ok(value) => println!("{value} minutes after the hour"),
        Err(why) => println!("no time: {why}"),
    }
}
