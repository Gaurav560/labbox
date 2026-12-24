// Chapter 3, a worked example: a tuple taken apart, and text with a format.  Run it with:  cargo run --example shift
fn shift_text(shift: (u8, f64, char)) -> String {
    let (crew, hours, section) = shift;
    format!("crew {crew:03}, {hours:.2} hours, section {section}")
}

fn main() {
    println!("{}", shift_text((4, 7.5, 'B')));
    println!("{}", shift_text((12, 6.458, 'A')));
}
