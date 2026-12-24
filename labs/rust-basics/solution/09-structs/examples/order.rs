// Chapter 9: a builder, a value that is put together call by call.  Run it with:  cargo run --example order
/// An order for the store. Only the part has to be named; the rest begins with the usual values.
struct Order {
    part: String,
    amount: u32,
    urgent: bool,
}

impl Order {
    fn new(part: &str) -> Order {
        Order { part: part.to_string(), amount: 1, urgent: false }
    }
    fn amount(mut self, amount: u32) -> Order {
        self.amount = amount;
        self
    }
    fn urgent(mut self) -> Order {
        self.urgent = true;
        self
    }
}

fn main() {
    let small = Order::new("fuse");
    let big = Order::new("blade bolt").amount(12).urgent();
    for order in [small, big] {
        println!("{} x {}, urgent: {}", order.amount, order.part, order.urgent);
    }
}
