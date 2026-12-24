// Chapter 17, a worked example: two generic functions.  Run it with:  cargo run --example bounds
/// How many items are larger than the limit.
fn count_above<T: PartialOrd>(items: &[T], limit: T) -> usize {
    let mut count = 0;
    for item in items {
        if *item > limit {
            count += 1;
        }
    }
    count
}

/// The first and the last item of a list, or None when it is empty.
fn ends<T: Copy>(items: &[T]) -> Option<(T, T)> {
    let first = *items.first()?;
    let last = *items.last()?;
    Some((first, last))
}

fn main() {
    println!("powers above 2000: {}", count_above(&[2100.0, 2490.0, 1650.0], 2000.0));
    println!("fault codes above 499: {}", count_above(&[204_u16, 512, 87], 499));
    println!("names after M: {}", count_above(&["Asha", "Ravi", "Nila"], "M"));

    println!("first and last code: {:?}", ends(&[204_u16, 512, 87]));
    println!("first and last hour: {:?}", ends(&['a', 'q', 'm']));
    println!("of an empty list: {:?}", ends::<f64>(&[]));
}
