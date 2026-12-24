// Chapter 24, it compiles and then stops on purpose: two borrows that do not go together.  cargo run --example double_borrow
use std::cell::RefCell;

fn main() {
    let parts = RefCell::new(vec!["fuse", "blade bolt"]);
    let list = parts.borrow(); // a shared borrow, still in use two lines further down
    parts.borrow_mut().push("bearing");
    println!("{list:?}");
}
