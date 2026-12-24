// Chapter 17, a worked example: a generic struct.  Run it with:  cargo run --example latest
/// The newest value of something, of any one type, and how many values have come so far.
struct Latest<T> {
    value: Option<T>,
    count: u32,
}

impl<T: Copy> Latest<T> {
    fn new() -> Latest<T> {
        Latest { value: None, count: 0 }
    }

    fn update(&mut self, value: T) {
        self.value = Some(value);
        self.count += 1;
    }

    /// The newest value, or another one when none has come yet.
    fn or(&self, other: T) -> T {
        self.value.unwrap_or(other)
    }
}

fn main() {
    let mut wind: Latest<f64> = Latest::new();
    println!("wind before the first reading: {}", wind.or(0.0));
    wind.update(12.4);
    wind.update(12.9);
    println!("wind now: {}, after {} readings", wind.or(0.0), wind.count);

    let mut hour: Latest<char> = Latest::new();
    hour.update('q');
    println!("shift now: {}", hour.or('-'));
}
