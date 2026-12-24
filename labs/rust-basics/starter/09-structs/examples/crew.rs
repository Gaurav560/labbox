// Chapter 9, a worked example: a repair crew as a struct.  Run it with:  cargo run --example crew
#[derive(Debug, Clone, PartialEq)]
struct Crew {
    name: String,
    people: u32,
}

impl Crew {
    /// Builds a Crew from a line like "North,4".
    fn from_line(line: &str) -> Crew {
        let parts: Vec<&str> = line.split(',').collect();
        Crew {
            name: parts[0].to_string(),
            people: parts[1].trim().parse().unwrap(),
        }
    }

    /// How many turbines the crew can check in a day: two people check three.
    fn turbines_a_day(&self) -> u32 {
        self.people / 2 * 3
    }

    /// True when the crew has people, but too few to check this many turbines in one day.
    fn too_small_for(&self, turbines: u32) -> bool {
        self.people > 0 && turbines > self.turbines_a_day()
    }
}

fn main() {
    let north = Crew::from_line("North, 4");
    println!("{north:?}");
    println!("{} checks {} turbines a day", north.name, north.turbines_a_day());
    println!("too small for 10 turbines? {}", north.too_small_for(10));
    println!("too small for 5 turbines? {}", north.too_small_for(5));
}
