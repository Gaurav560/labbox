// Chapter 24: the same two crews. Each one knows the other, but does not own it.  cargo run --example weak
use std::cell::RefCell;
use std::rc::{Rc, Weak};

/// A crew, and the crew that stands in for it when it is ill.
struct Crew {
    name: String,
    stand_in: RefCell<Weak<Crew>>,
}

impl Drop for Crew {
    fn drop(&mut self) {
        println!("the {} crew is dropped", self.name);
    }
}

fn crew(name: &str) -> Rc<Crew> {
    Rc::new(Crew { name: name.to_string(), stand_in: RefCell::new(Weak::new()) })
}

fn main() {
    let north = crew("North");
    let south = crew("South");
    *north.stand_in.borrow_mut() = Rc::downgrade(&south);
    *south.stand_in.borrow_mut() = Rc::downgrade(&north);
    println!("owners: {} and {}", Rc::strong_count(&north), Rc::strong_count(&south));

    if let Some(other) = north.stand_in.borrow().upgrade() {
        println!("{} stands in for {}", other.name, north.name);
    }
    drop(south);
    println!("is anybody there for North now? {}", north.stand_in.borrow().upgrade().is_some());
    println!("the end of main");
}
