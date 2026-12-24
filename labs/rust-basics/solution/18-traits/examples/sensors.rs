// Chapter 18: the chapter's program. It compiles once both tasks are done. Run it with  cargo run --example sensors
use ch18_traits::{report, Anemometer, PowerMeter, Reading, Sensor};

fn main() {
    let r = Reading::new("T07", 12.43, 2100.0);
    println!("{r}");
    println!("{r:?}");

    let sensors: Vec<Box<dyn Sensor>> = vec![
        Box::new(Anemometer { turbine: "T07".to_string(), wind_ms: 12.43 }),
        Box::new(PowerMeter { turbine: "T07".to_string(), kw: 2100.0 }),
        Box::new(Anemometer { turbine: "T12".to_string(), wind_ms: 7.5 }),
    ];
    for line in report(&sensors) {
        println!("{line}");
    }
}
