// Chapter 22, a worked example: a small function and its tests.  Run the tests with:  cargo test --example duration
/// Minutes as a text like "2 h 05 min". More than a day is an error.
fn duration(minutes: u32) -> Result<String, String> {
    if minutes > 1_440 {
        return Err(format!("{minutes} minutes are more than a day"));
    }
    Ok(format!("{} h {:02} min", minutes / 60, minutes % 60))
}

fn main() {
    println!("{:?}", duration(125));
}

#[test]
fn duration_edges() {
    assert_eq!(duration(0), Ok("0 h 00 min".to_string()));
    assert_eq!(duration(59), Ok("0 h 59 min".to_string())); // just below an hour
    assert_eq!(duration(60), Ok("1 h 00 min".to_string())); // exactly an hour
    assert_eq!(duration(1_440), Ok("24 h 00 min".to_string())); // exactly a day is allowed
}

#[test]
fn duration_refuses_more_than_a_day() {
    assert!(duration(5_000).is_err());
    assert_eq!(duration(1_441), Err("1441 minutes are more than a day".to_string()));
}

#[test]
fn compare_decimals_with_a_tolerance() {
    let sum = 0.1 + 0.2;
    assert!(sum != 0.3); // it is 0.30000000000000004
    assert!((sum - 0.3_f64).abs() < 0.001); // but it is closer than a thousandth
}
