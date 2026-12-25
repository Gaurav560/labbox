use ch09_structs::*;

#[test]
fn labbox_checks() {
    task("from_line", || {
        trying("Reading::from_line(\"T07,2026-11-24 10:10,12.4,2100\")");
        let got = Reading::from_line("T07,2026-11-24 10:10,12.4,2100");
        let want = Reading { turbine: "T07".into(), time: "2026-11-24 10:10".into(), wind_ms: 12.4, power_kw: 2100.0 };
        if got != want {
            let why = if got.time != want.time && want.time.replace(' ', "").contains(&got.time) {
                "The time is the whole second part of the line, the date and the clock with the space between them. Only the two numbers need cleaning."
            } else {
                "Each belongs in the field of that name."
            };
            return Err(differs(&format!("the line has four parts: turbine, time, wind, power. {why}"), &want, &got));
        }
        trying("Reading::from_line(\"T31,2026-11-24 10:10, 25.6 , 0\")");
        let got = Reading::from_line("T31,2026-11-24 10:10, 25.6 , 0");
        if !close(got.wind_ms, 25.6) || got.power_kw != 0.0 {
            return Err(differs("in a line with spaces around its numbers, the wind is 25.6 and the power 0.", (25.6, 0.0), (got.wind_ms, got.power_kw)));
        }
        let decimals = "T12,2026-11-24 10:20,7.5,140.8";
        trying(format!("Reading::from_line({decimals:?}). The power can have a fraction too, and the field is an f64"));
        let got = Reading::from_line(decimals);
        if got.turbine != "T12" || got.time != "2026-11-24 10:20" || !close(got.wind_ms, 7.5) || !close(got.power_kw, 140.8) {
            let want = Reading { turbine: "T12".into(), time: "2026-11-24 10:20".into(), wind_ms: 7.5, power_kw: 140.8 };
            return Err(differs(&format!("{decimals:?} gives another reading. Both numbers can have a fraction."), &want, &got));
        }
        Ok("A line became one Reading with four named fields.".into())
    });
    task("underperforming", || {
        let r = |wind: f64, kw: f64| Reading { turbine: "T".into(), time: "t".into(), wind_ms: wind, power_kw: kw };
        let cases = [(7.5, 140.0, true), (7.5, 305.0, false), (14.0, 1900.0, true), (14.0, 2100.0, false), (2.0, 0.0, false), (26.0, 0.0, false),
                     (7.5, 250.0, false), (2.0, -5.0, false), (10.0, 0.0, true), (14.0, -5.0, true), (26.0, -5.0, false), (3.0, -5.0, false), (25.0, -5.0, false),
                     (7.5, 249.6, true), (3.5, 0.4, false)];
        for (wind, kw, want) in cases {
            trying(format!("underperforming() on a reading of {kw} kW at {wind} m/s"));
            let got = r(wind, kw).underperforming();
            if got != want {
                let expected = r(wind, kw).expected_kw();
                let why = if want && kw <= 0.0 {
                    format!(" It stands still in a good wind, and the power curve expects {expected:.0} kW there. So something is badly wrong with it. \
                        Whether you judge a turbine depends on what is expected of it, and not on what it makes.")
                } else if kw < 0.0 {
                    format!(" An idle turbine takes a little power from the grid. The power curve gives {expected} kW at {wind} m/s: nothing is \
                        expected of it, so it is not underperforming.")
                } else if kw == 250.0 {
                    " That is exactly 80 percent, and only less than 80 percent is too little.".to_string()
                } else {
                    format!(" The power curve expects {} kW there, and 80 percent of that is {} kW.", (expected * 100.0).round() / 100.0,
                            (expected * 80.0).round() / 100.0)
                };
                return Err(differs(&format!("a turbine that makes {kw} kW at {wind} m/s: underperforming should be {want}.{why}"), want, got));
            }
        }
        Ok("True below 80 percent of the power curve, and never while nothing is expected.".into())
    });
}
