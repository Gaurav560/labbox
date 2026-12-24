// Chapter 5, a worked example: Rust's three loops.  Run it with:  cargo run --example loops
fn long_repairs(repairs: [u32; 5]) -> u32 {
    let mut long = 0;
    for minutes in repairs {
        if minutes > 60 {
            long += 1;
        }
    }
    long
}

fn main() {
    println!("repairs of more than an hour: {}", long_repairs([12, 95, 40, 180, 75]));

    let mut oil = 100; // litres in a gearbox that loses 15 a day
    let mut days = 0;
    while oil >= 40 {
        oil -= 15;
        days += 1;
    }
    println!("less than 40 litres after {days} days");

    let mut tries = 0;
    let answer = loop {
        tries += 1;
        if tries == 3 {
            break "the turbine answered";
        }
    };
    println!("{answer} on try {tries}");
}
