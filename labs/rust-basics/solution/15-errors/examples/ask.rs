// Chapter 15, a worked example: ask the person at the keyboard.  Run it with:  cargo run --example ask
use std::error::Error;
use std::io::{self, Write};

/// Asks one question and gives back the answer, without the line end.
fn ask(question: &str) -> Result<String, io::Error> {
    print!("{question} ");
    io::stdout().flush()?; // the line is not finished yet, so send it to the screen now

    let mut answer = String::new();
    let bytes = io::stdin().read_line(&mut answer)?;
    if bytes == 0 {
        return Err(io::Error::other("nobody answered")); // the input has ended
    }
    Ok(answer.trim().to_string())
}

fn main() -> Result<(), Box<dyn Error>> {
    let wind = loop {
        let answer = ask("Wind speed in m/s?")?;
        match answer.parse::<f64>() {
            Ok(wind) => break wind,
            Err(_) => println!("That is not a number: {answer:?}. Once more, please."),
        }
    };
    println!("{wind} m/s is {:.0} km/h", wind * 3.6);
    Ok(())
}
