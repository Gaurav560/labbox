// Chapter 9, a worked example: a repair crew that grows.  Run it with:  cargo run --example hire
#[derive(Debug)]
struct Crew {
    name: String,
    people: u32,
}

impl Crew {
    /// More people join the crew.
    fn hire(&mut self, more: u32) {
        self.people += more;
    }
}

fn main() {
    let mut north = Crew { name: "North".to_string(), people: 4 };
    north.hire(2);
    println!("{north:?}");

    north.name = "North and East".to_string(); // a field can also be changed directly
    println!("{} has {} people", north.name, north.people);
}
