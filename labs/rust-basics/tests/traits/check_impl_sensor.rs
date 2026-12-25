use ch18_traits::*;

#[test]
fn labbox_checks() {
    task("impl_sensor", || {
        let m: &dyn Sensor = &PowerMeter { turbine: "T07".into(), kw: 2100.0 }; // as a Sensor, so that only the trait counts
        for (method, got, want) in [("id", m.id(), "T07 power meter"), ("value", format!("{:?}", m.value()), "2100.0"), ("unit", m.unit().to_string(), "kW"),
                                    ("describe", m.describe(), "T07 power meter reads 2100.0 kW")] {
            if got != want {
                return Err(differs(&format!("A PowerMeter for T07 at 2100 kW: {method}() gives another answer."), want, got));
            }
        }
        let want = ["T12 anemometer reads 7.5 m/s", "T31 power meter reads 480.5 kW"];
        let sensors: Vec<Box<dyn Sensor>> = vec![Box::new(Anemometer { turbine: "T12".into(), wind_ms: 7.5 }), Box::new(PowerMeter { turbine: "T31".into(), kw: 480.5 })];
        let got = report(&sensors);
        if got != want {
            return Err(differs("report() should describe both kinds of sensor, one line for each.", want, got));
        }
        Ok("Two different types, one trait, in one Vec<Box<dyn Sensor>>.".into())
    });
}
