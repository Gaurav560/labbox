// Chapter 20, a worked example: closures, and a function that returns one.  Run it with:  cargo run --example due
/// A rule that is true when the last check-up was too many days ago.
fn due_after(limit_days: u32) -> impl Fn(u32) -> bool {
    move |days_ago: u32| days_ago >= limit_days
}

fn main() {
    let hours = 10.0 / 60.0;
    let energy = |kw: f64| kw * hours;
    println!("ten minutes at 2100 kW: {} kWh", energy(2100.0));

    let turbine_is_due = due_after(180);
    let boat_is_due = due_after(30);
    println!("a turbine, last checked 45 days ago: {}", turbine_is_due(45));
    println!("a boat, last checked 45 days ago: {}", boat_is_due(45));
}
