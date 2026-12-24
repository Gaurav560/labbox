// Chapter 24, it compiles and then stops on purpose: a loan that lasts longer than it looks.  cargo run --example double_borrow
use std::cell::RefCell;

fn main() {
    let parts = RefCell::new(vec!["fuse", "blade bolt"]);
    let list = parts.borrow(); // a loan for reading, with a name
    println!("{list:?}"); // after this line nobody uses `list` any more
    parts.borrow_mut().push("bearing");
}
