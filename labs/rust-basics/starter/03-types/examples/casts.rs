// Chapter 3, a worked example: a number that does not fit its new type.  Run it with:  cargo run --example casts
fn main() {
    let sideways: f64 = 70_000.0; // the largest i16 is 32,767
    println!("{sideways} as i16 is {}", sideways as i16);

    let faults: u32 = 260; // the largest u8 is 255
    println!("{faults} as u8 is {}", faults as u8);

    let change: i32 = -1; // a u32 has no numbers below zero
    println!("{change} as u32 is {}", change as u32);

    println!("u8::try_from(250) is {:?}", u8::try_from(250));
    println!("u8::try_from({faults}) is {:?}", u8::try_from(faults));
}
