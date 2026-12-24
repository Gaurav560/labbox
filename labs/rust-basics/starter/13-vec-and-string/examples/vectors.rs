// Chapter 13, a worked example: what a Vec can do.  Run it with:  cargo run --example vectors
fn main() {
    let mut winds: Vec<f64> = vec![9.5, 12.0, 8.0];
    winds.push(12.0);
    println!("{} readings: {winds:?}", winds.len());

    for wind in &mut winds {
        *wind += 0.5; // this sensor reads half a metre per second too low
    }
    println!("corrected: {winds:?}");

    winds.sort_by(|a, b| a.total_cmp(b));
    winds.dedup();
    println!("sorted, repeats removed: {winds:?}");
    println!("is 10.0 in it? {}", winds.contains(&10.0));
    println!("place 1: {}, place 7: {:?}", winds[1], winds.get(7));

    winds.insert(0, 3.5);
    let last = winds.pop();
    let first = winds.remove(0);
    println!("took out {first} and {last:?}, left: {winds:?}");
}
