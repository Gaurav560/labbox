// Chapter 18, a worked example: ==, <, + and a starting value for your own type.  Run it with:  cargo run --example operators
use std::cmp::Ordering;
use std::ops::Add;

/// How long a turbine stood still, as the technicians write it down: 1 h 30 min, or 0 h 90 min.
#[derive(Debug, Clone, Copy, Default)]
struct Downtime {
    hours: u32,
    minutes: u32,
}

impl Downtime {
    fn total(&self) -> u32 {
        self.hours * 60 + self.minutes
    }
}

impl PartialEq for Downtime {
    fn eq(&self, other: &Downtime) -> bool {
        self.total() == other.total()
    }
}

impl Eq for Downtime {}

impl Ord for Downtime {
    fn cmp(&self, other: &Downtime) -> Ordering {
        self.total().cmp(&other.total())
    }
}

impl PartialOrd for Downtime {
    fn partial_cmp(&self, other: &Downtime) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl Add for Downtime {
    type Output = Downtime;

    fn add(self, other: Downtime) -> Downtime {
        let total = self.total() + other.total();
        Downtime { hours: total / 60, minutes: total % 60 }
    }
}

fn main() {
    let monday = Downtime { hours: 1, minutes: 30 };
    let tuesday = Downtime { hours: 0, minutes: 90 };
    let friday = Downtime { hours: 1, minutes: 5 };
    println!("monday == tuesday? {}", monday == tuesday);
    println!("friday < monday?   {}", friday < monday);

    let mut stops = vec![monday, tuesday, friday];
    stops.sort();
    println!("the shortest: {:?}", stops[0]);

    let mut week = Downtime::default();
    for stop in stops {
        week = week + stop;
    }
    println!("together: {} h {} min", week.hours, week.minutes);
}
