// Chapter 10: a value that goes from one state to the next.  Run it with:  cargo run --example repair
/// Each state holds only what is known by then.
#[derive(Debug)]
enum Repair {
    Reported,
    Planned { day: u32 },
    Done { day: u32, hours: u32 },
}

impl Repair {
    /// The state after this one (the numbers are made up). What is done stays done.
    fn next(self) -> Repair {
        match self {
            Repair::Reported => Repair::Planned { day: 3 },
            Repair::Planned { day } => Repair::Done { day, hours: 5 },
            Repair::Done { day, hours } => Repair::Done { day, hours },
        }
    }
}

fn main() {
    let mut repair = Repair::Reported;
    for _ in 0..4 {
        println!("{repair:?}");
        repair = repair.next();
    }
}
