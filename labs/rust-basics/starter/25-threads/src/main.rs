// Chapter 25: run it with  cargo run
use ch25_threads::{collect_alerts, parallel_totals};

fn main() {
    let totals = parallel_totals(&[vec![2100.0, 2180.0], vec![140.0, 165.0], vec![305.0]]);
    println!("totals: {totals:?}");

    let logs = [
        ("T07".to_string(), vec![2100.0, 2180.0]),
        ("T12".to_string(), vec![140.0, 165.0, 90.0]),
        ("T19".to_string(), vec![305.0, 150.0]),
    ];
    let alerts = collect_alerts(&logs, 200.0);
    println!("alerts: {alerts:?}");
}
