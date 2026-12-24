// Chapter 11, a worked example: read a rotor speed, or skip it.  Run it with:  cargo run --example rotor
/// The number in a text like "14.5 rpm", or None when the text looks different.
fn rotor_speed(text: &str) -> Option<f64> {
    let parts: Vec<&str> = text.split(' ').collect();
    let [number, "rpm"] = parts[..] else {
        return None;
    };
    let Ok(speed) = number.parse::<f64>() else {
        return None;
    };
    Some(speed)
}

fn main() {
    for text in ["14.5 rpm", "fast rpm", "14.5 kmh", "14.5"] {
        println!("{text:?} -> {:?}", rotor_speed(text));
    }

    if let Some(speed) = rotor_speed("12 rpm") {
        println!("one turn takes {} seconds", 60.0 / speed);
    }
}
