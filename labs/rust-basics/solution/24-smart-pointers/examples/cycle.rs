// Chapter 24: two crews that own each other are never freed.  cargo run --example cycle
use std::cell::RefCell;
use std::rc::Rc;

/// A crew, and the crew that stands in for it when it is ill.
struct Crew {
    name: String,
    stand_in: RefCell<Option<Rc<Crew>>>,
}

impl Drop for Crew {
    fn drop(&mut self) {
        println!("the {} crew is dropped", self.name);
    }
}

fn crew(name: &str) -> Rc<Crew> {
    Rc::new(Crew { name: name.to_string(), stand_in: RefCell::new(None) })
}

fn main() {
    let _east = crew("East"); // stands alone
    let north = crew("North");
    let south = crew("South");
    *north.stand_in.borrow_mut() = Some(Rc::clone(&south));
    *south.stand_in.borrow_mut() = Some(Rc::clone(&north));
    println!("owners: {} and {}", Rc::strong_count(&north), Rc::strong_count(&south));
    println!("the end of main");
}
