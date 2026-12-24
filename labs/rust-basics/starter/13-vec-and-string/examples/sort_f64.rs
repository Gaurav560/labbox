// Chapter 13: this program is broken on purpose. The compiler refuses to sort decimal numbers with sort().
fn main() {
    let mut winds: Vec<f64> = vec![9.5, 12.0, 8.0];
    winds.sort();
    println!("{winds:?}");
}
