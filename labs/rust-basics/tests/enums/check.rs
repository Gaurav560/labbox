use ch10_enums::*;

#[test]
fn labbox_checks() {
    task("classify", || {
        let cases = [((12.4, 2100.0, None), Status::Generating { kw: 2100.0 }), ((2.1, 0.0, None), Status::Calm),
                     ((25.0, 0.0, None), Status::StormStop), ((14.0, 0.0, Some(512)), Status::Fault(512)),
                     ((1.0, 0.0, Some(7)), Status::Fault(7)), ((3.0, 10.0, None), Status::Generating { kw: 10.0 }),
                     ((24.9, 2500.0, None), Status::Generating { kw: 2500.0 }), ((31.0, 0.0, Some(90)), Status::Fault(90)),
                     ((14.0, 0.0, None), Status::Generating { kw: 0.0 })];
        for ((wind, kw, fault), want) in cases {
            trying(format!("classify({wind}, {kw}, {fault:?})"));
            let got = classify(wind, kw, fault);
            if got != want {
                let why = if fault.is_some() {
                    "A turbine with a fault code is in fault, whatever the wind."
                } else if wind == 3.0 || wind == 25.0 {
                    "Mind the edge: it generates from exactly 3 m/s, and stops from exactly 25 m/s."
                } else if kw == 0.0 && wind == 14.0 {
                    "Without a fault only the wind decides, and never the power. (A turbine that makes nothing in a good wind still has a power: 0 kW.)"
                } else {
                    "Without a fault, the wind decides."
                };
                return Err(differs(&format!("classify({wind}, {kw}, {fault:?}) should be {want:?}. {why}"), want, got));
            }
        }
        Ok("Every variant built, one of them carrying its power, one its fault code.".into())
    });
    task("peak_power", || {
        let cases: [(&[f64], Option<f64>, &str); 5] = [
            (&[2100.0, 2400.0, 2250.0], Some(2400.0), "The largest of the three is 2400."),
            (&[1500.0, 1800.0, 2400.0, 1650.0, 2100.0], Some(2400.0), "This log goes up, down and up again. Go through all of it, and compare \
                                                                       each reading with the largest one so far."),
            (&[5.0], Some(5.0), "One reading is its own peak."),
            (&[], None, "An empty log has no peak."),
            (&[-12.0, -8.0, -10.0], Some(-8.0), "An idle turbine takes power from the grid, so every reading can be below \
                                                 zero. Then 0 was never in the log: start with the first reading, not with 0."),
        ];
        for (log, want, why) in cases {
            trying(format!("peak_power({log:?})"));
            let got = peak_power(log);
            if got != want {
                return Err(differs(&format!("peak_power({log:?}) should be {want:?}. {why}"), want, got));
            }
        }
        Ok("No peak of nothing: None says so, and the caller must handle it.".into())
    });
}
