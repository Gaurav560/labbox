// Chapter 26, a worked example: three suppliers, asked for a price.  cargo run --example prices
use std::time::{Duration, Instant};

use tokio::task::JoinSet;
use tokio::time::sleep;

#[derive(Debug)]
struct Offer {
    supplier: String,
    price: u32,
}

/// Asks one supplier what a blade bolt costs. The answer takes a while (the waits and the prices are made up).
async fn ask(supplier: String) -> Offer {
    let (wait_ms, price) = match supplier.as_str() {
        "Bolt House" => (300, 45),
        "Steel Yard" => (200, 52),
        _ => (100, 48),
    };
    sleep(Duration::from_millis(wait_ms)).await;
    Offer { supplier, price }
}

#[tokio::main]
async fn main() {
    let suppliers = ["Bolt House", "Steel Yard", "Fast Parts"];

    let start = Instant::now();
    for supplier in suppliers {
        ask(supplier.to_string()).await;
    }
    println!("one after another: {} ms", start.elapsed().as_millis());

    let start = Instant::now();
    let mut set = JoinSet::new();
    for supplier in suppliers {
        set.spawn(ask(supplier.to_string()));
    }
    let mut offers = Vec::new();
    while let Some(answer) = set.join_next().await {
        let offer = answer.unwrap();
        println!("{} answers after {} ms", offer.supplier, start.elapsed().as_millis());
        offers.push(offer);
    }

    offers.sort_by(|a, b| a.price.cmp(&b.price));
    println!("cheapest: {:?}", offers[0]);
}
