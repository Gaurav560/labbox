// Chapter 20, a worked example: three kinds of closures, and a list of them.  Run it with:  cargo run --example kinds
fn main() {
    let limit = 200.0;
    let low = |kw: f64| kw < limit; // Fn: it only reads what it captured
    println!("140 is low: {}, 2100 is low: {}", low(140.0), low(2100.0));

    let mut calls = 0;
    let mut count = || calls += 1; // FnMut: it changes what it captured
    count();
    count();
    println!("called {calls} times");

    let name = String::from("T07");
    let hand_over = || name; // FnOnce: it gives away what it captured
    println!("handed over: {}", hand_over());

    let conversions: Vec<(&str, Box<dyn Fn(f64) -> f64>)> = vec![
        ("MW", Box::new(|kw: f64| kw / 1000.0)),
        ("kWh in ten minutes", Box::new(|kw: f64| kw * 10.0 / 60.0)),
    ];
    for (unit, convert) in &conversions {
        println!("2100 kW is {} {unit}", convert(2100.0));
    }
}
