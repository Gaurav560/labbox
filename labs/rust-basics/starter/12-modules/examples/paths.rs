// Chapter 12, a worked example: one function, two paths.  Run it with:  cargo run --example paths
mod crew {
    pub mod phone {
        /// The phone extension of the person on duty.
        pub fn extension(weekend: bool) -> u32 {
            if weekend { 207 } else { 204 }
        }
    }

    pub use phone::extension;
}

fn main() {
    println!("the long path: {}", crew::phone::extension(true));
    println!("the short path: {}", crew::extension(true));
}
