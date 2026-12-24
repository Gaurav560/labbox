// Chapter 11, a worked example: what to do about an alarm.  Run it with:  cargo run --example alarm
enum Alarm {
    DoorOpen,
    Ice { cm: f64 },
    Smoke(u8),
}

/// One sentence for the person on duty.
fn action(alarm: &Alarm) -> String {
    match alarm {
        Alarm::DoorOpen => "close the door at the next visit".to_string(),
        Alarm::Ice { cm } if *cm < 1.0 => "thin ice, keep watching".to_string(),
        Alarm::Ice { cm } => format!("{cm} cm of ice, stop the turbine"),
        Alarm::Smoke(floor @ 0..=2) => format!("smoke on floor {floor}, leave by the door"),
        Alarm::Smoke(floor) => format!("smoke on floor {floor}, leave by the rope"),
    }
}

fn main() {
    let alarms = [Alarm::DoorOpen, Alarm::Ice { cm: 0.4 }, Alarm::Ice { cm: 3.5 }, Alarm::Smoke(2), Alarm::Smoke(3)];
    for alarm in &alarms {
        println!("{}", action(alarm));
    }
}
