//! Chapter 17: generics. One function or type, for many types, checked by the compiler.

/// The largest item of any list whose items can be compared and copied: power readings, fault codes, hours.
pub fn largest<T: PartialOrd + Copy>(items: &[T]) -> Option<T> {
    // TODO (task largest): the largest item, or None for an empty list. Use only what the two bounds allow.
    todo!("the largest of {} items", items.len())
}

/// A named series of values of any one type: kW readings (f64), fault codes (u16), ...
#[derive(Debug, Clone)]
pub struct Series<T> {
    pub name: String,
    pub values: Vec<T>,
}

impl<T: PartialOrd + Copy> Series<T> {
    pub fn new(name: &str) -> Series<T> {
        Series { name: name.to_string(), values: Vec::new() }
    }

    pub fn push(&mut self, value: T) {
        self.values.push(value);
    }

    /// The series' largest value, if it has any.
    pub fn peak(&self) -> Option<T> {
        // TODO (task series_peak): the largest value of this series. The work is done elsewhere in this file already.
        todo!("the peak of {}", self.name)
    }
}
