// Chapter 27, a worked example: a map whose keys are pieces of the text.  cargo run --example parts
use std::collections::HashMap;

/// How often each word stands in a text. The keys are slices of the text, so no word is copied.
fn count_words(text: &str) -> HashMap<&str, u32> {
    let mut counts = HashMap::new();
    for word in text.split_whitespace() {
        *counts.entry(word).or_insert(0) += 1;
    }
    counts
}

fn main() {
    let used = "bolt fuse bolt cable fuse bolt"; // the parts that the crews used this week
    let counts = count_words(used);
    println!("{} kinds of parts", counts.len());
    println!("bolt: {}, fuse: {}, cable: {}", counts["bolt"], counts["fuse"], counts["cable"]);
}
