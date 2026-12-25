// Chapter 19, a worked example: a struct that borrows from a list.  Run it with:  cargo run --example blades
/// One blade of a turbine, with the cracks that an inspector counted on it.
struct Blade {
    name: String,
    cracks: u32,
}

/// The two ends of a list of blades. Both fields point into the list they came from.
struct Extremes<'a> {
    best: &'a Blade,
    worst: &'a Blade,
}

impl<'a> Extremes<'a> {
    fn find(blades: &'a [Blade]) -> Option<Extremes<'a>> {
        let mut best = blades.first()?;
        let mut worst = best;
        for blade in blades {
            if blade.cracks < best.cracks {
                best = blade;
            }
            if blade.cracks > worst.cracks {
                worst = blade;
            }
        }
        Some(Extremes { best, worst })
    }
}

fn main() {
    let blades = vec![
        Blade { name: "T07 A".to_string(), cracks: 2 },
        Blade { name: "T07 B".to_string(), cracks: 0 },
        Blade { name: "T12 C".to_string(), cracks: 5 },
    ];
    if let Some(found) = Extremes::find(&blades) {
        println!("best: {} with {}, worst: {} with {}", found.best.name, found.best.cracks, found.worst.name, found.worst.cracks);
    }
    println!("of no blades at all: {}", if Extremes::find(&[]).is_none() { "None" } else { "Some" });
}
