// Chapter 11: this program is broken on purpose. One case is missing, and the compiler says which one.
enum Alarm {
    DoorOpen,
    Ice { cm: f64 },
    Smoke(u8),
}

fn action(alarm: &Alarm) -> String {
    match alarm {
        Alarm::DoorOpen => "close the door at the next visit".to_string(),
        Alarm::Ice { cm } => format!("{cm} cm of ice"),
    }
}

fn main() {
    println!("{}", action(&Alarm::DoorOpen));
    println!("{}", action(&Alarm::Ice { cm: 3.5 }));
    println!("{}", action(&Alarm::Smoke(2)));
}
