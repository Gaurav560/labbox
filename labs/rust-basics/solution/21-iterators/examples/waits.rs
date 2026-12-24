// Chapter 21, a worked example: an iterator of your own.  Run it with:  cargo run --example waits
/// How long to wait before the next try, in seconds: 1, 2, 4, 8 and so on, but never more than `longest`.
struct Waits {
    next: u32,
    longest: u32,
}

impl Iterator for Waits {
    type Item = u32;

    fn next(&mut self) -> Option<u32> {
        let wait = self.next;
        self.next = (wait * 2).min(self.longest);
        Some(wait)
    }
}

/// Takes every iterator that hands out u32 values, whoever wrote it.
fn as_text(seconds: impl Iterator<Item = u32>) -> String {
    let parts: Vec<String> = seconds.map(|s| format!("{s} s")).collect();
    parts.join(", ")
}

fn main() {
    let mut waits = Waits { next: 1, longest: 60 };
    println!("{:?} {:?} {:?}", waits.next(), waits.next(), waits.next());

    let nine = Waits { next: 1, longest: 60 }.take(9);
    println!("{}", as_text(nine));
    println!("{}", as_text([30, 60].into_iter()));

    let together: u32 = Waits { next: 1, longest: 60 }.take(9).sum();
    println!("nine waits together: {together} s");
}
