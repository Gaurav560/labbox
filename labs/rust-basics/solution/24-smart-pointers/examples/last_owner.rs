// Chapter 24, a worked example: a small smart pointer of our own, with Deref and Drop.  cargo run --example last_owner
use std::ops::Deref;
use std::rc::Rc;

/// Holds a value, lets you use it like the value itself, and says when it goes.
struct Tracked<T> {
    value: T,
}

impl<T> Deref for Tracked<T> {
    type Target = T;
    fn deref(&self) -> &T {
        &self.value
    }
}

impl<T> Drop for Tracked<T> {
    fn drop(&mut self) {
        println!("    (dropped)");
    }
}

fn new_store() -> Tracked<Vec<&'static str>> {
    Tracked { value: vec!["fuse", "blade bolt"] }
}

fn main() {
    println!("{} parts, without a name", new_store().len());
    println!("the next line");

    let store = Rc::new(new_store());
    let van = Rc::clone(&store);
    println!("{} parts, {} owners", store.len(), Rc::strong_count(&store));
    drop(store);
    println!("one owner is gone, one is left");
    drop(van);
    println!("the end of main");
}
