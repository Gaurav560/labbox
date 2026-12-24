// Chapter 18, a worked example: a trait of your own.  Run it with:  cargo run --example service
/// Anything that needs a check-up at regular times.
trait Service {
    fn name(&self) -> String;
    fn days(&self) -> u32;

    /// A default method: every type gets it, and may replace it.
    fn plan(&self) -> String {
        format!("{}: every {} days", self.name(), self.days())
    }
}

struct Turbine {
    id: String,
}

struct Boat {
    seats: u32,
}

impl Service for Turbine {
    fn name(&self) -> String {
        format!("turbine {}", self.id)
    }
    fn days(&self) -> u32 {
        180
    }
}

impl Service for Boat {
    fn name(&self) -> String {
        format!("boat with {} seats", self.seats)
    }
    fn days(&self) -> u32 {
        30
    }
    fn plan(&self) -> String {
        format!("{}: every {} days, and after every storm", self.name(), self.days())
    }
}

fn main() {
    let list: Vec<Box<dyn Service>> = vec![Box::new(Turbine { id: "T07".to_string() }), Box::new(Boat { seats: 12 })];
    for item in &list {
        println!("{}", item.plan());
    }
}
