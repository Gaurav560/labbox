// Chapter 24, a worked example: three ways to end a loan in time.  cargo run --example short_borrow
use std::cell::RefCell;

fn main() {
    let parts = RefCell::new(vec!["fuse", "blade bolt"]);

    println!("{:?}", parts.borrow()); // 1. without a name, the loan is over at the end of the line
    parts.borrow_mut().push("bearing");

    {
        let list = parts.borrow();
        println!("{list:?}");
    } // 2. in a block of its own, the loan is over here
    parts.borrow_mut().push("fan belt");

    let list = parts.borrow();
    println!("{list:?}");
    drop(list); // 3. or you give it back yourself
    parts.borrow_mut().push("oil filter");

    println!("{} parts", parts.borrow().len());
}
