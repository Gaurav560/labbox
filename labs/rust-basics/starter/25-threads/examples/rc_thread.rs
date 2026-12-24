// Chapter 25, broken on purpose: an Rc may not go to another thread.  cargo run --example rc_thread
use std::rc::Rc;
use std::thread;

fn main() {
    let parts = Rc::new(vec!["fuse", "blade bolt"]);
    let handle = thread::spawn(move || parts.len());
    println!("{} parts", handle.join().unwrap());
}
