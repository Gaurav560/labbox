// Chapter 10, a worked example: how well does a turbine's radio reach us?  Run it with:  cargo run --example signal
#[derive(Debug, PartialEq)]
enum Signal {
    Lost,
    Weak { percent: u8 },
    Good(u8),
}

/// The signal of a turbine from its strength in percent, or from None when nothing was heard.
fn signal(strength: Option<u8>) -> Signal {
    match strength {
        None => Signal::Lost,
        Some(p) => {
            if p < 30 {
                Signal::Weak { percent: p }
            } else {
                Signal::Good(p)
            }
        }
    }
}

fn main() {
    println!("T07: {:?}", signal(Some(80)));
    println!("T12: {:?}", signal(Some(12)));
    println!("T19: {:?}", signal(None));
}
