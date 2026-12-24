// Chapter 24, a worked example: two vans share one store of spare parts.  cargo run --example store
use std::cell::RefCell;
use std::rc::Rc;

fn main() {
    let store = Rc::new(RefCell::new(vec!["fuse", "blade bolt"]));
    let van_a = Rc::clone(&store);
    let van_b = Rc::clone(&store);
    println!("owners: {}", Rc::strong_count(&store));

    van_a.borrow_mut().push("bearing"); // van A brings a part
    let taken = van_b.borrow_mut().remove(0); // van B takes the first one
    println!("van B took the {taken}");
    println!("in the store: {:?}", store.borrow());

    drop(van_b); // van B is sold
    println!("owners: {}, parts: {}", Rc::strong_count(&store), van_a.borrow().len());
}
