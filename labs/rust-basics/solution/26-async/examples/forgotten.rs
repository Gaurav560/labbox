// Chapter 26, it warns on purpose: a future that nobody runs.  cargo run --example forgotten
async fn ask(supplier: &str) {
    println!("asking {supplier}");
}

#[tokio::main]
async fn main() {
    ask("Bolt House").await;
    ask("Steel Yard");
    println!("done");
}
