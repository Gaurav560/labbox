// Chapter 3, a worked example: which share of the turbines is online?  Run it with:  cargo run --example online
fn online_percent(online: u32, all: u32) -> f64 {
    online as f64 / all as f64 * 100.0
}

fn main() {
    let (online, all): (u32, u32) = (37, 40);
    println!("converted first: {} %", online_percent(online, all));
    println!("converted last:  {} %", (online * 100 / all) as f64);
    println!("never converted: {} %", online / all * 100);
}
