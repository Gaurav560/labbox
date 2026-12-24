// Chapter 14, a worked example: has this message been here before?  Run it with:  cargo run --example seen
use std::collections::HashSet;

fn main() {
    let mut seen: HashSet<&str> = HashSet::new();
    for message in ["T07 10:10", "T12 10:10", "T07 10:10", "T07 10:20"] {
        if seen.contains(message) {
            println!("again: {message}");
        } else {
            seen.insert(message);
        }
    }
    println!("{} different messages", seen.len());

    let list = ["T07", "T12", "T07"];
    let turbines: HashSet<&str> = list.iter().copied().collect();
    println!("{} names in the list, {} in the set", list.len(), turbines.len());
}
