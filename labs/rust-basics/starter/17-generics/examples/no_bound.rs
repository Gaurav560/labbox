// Chapter 17: this program is broken on purpose. The compiler says which ability of T is missing.
fn count_above<T>(items: &[T], limit: T) -> usize {
    let mut count = 0;
    for item in items {
        if *item > limit {
            count += 1;
        }
    }
    count
}

fn main() {
    println!("{}", count_above(&[2100.0, 2490.0, 1650.0], 2000.0));
}
