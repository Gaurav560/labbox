use ch18_traits::*;

#[test]
fn labbox_checks() {
    task("impl_display", || {
        for (turbine, wind_ms, power_kw, want) in [("T07", 12.43, 2100.0, "T07: 12.4 m/s, 2100 kW"), ("T31", 3.06, 2499.6, "T31: 3.1 m/s, 2500 kW")] {
            let got = format!("{}", Reading::new(turbine, wind_ms, power_kw)); // with {}, so that only Display counts
            if got != want {
                let why = if got.is_empty() {
                    "Nothing arrived: write into the formatter with write!(f, ...). A println! goes to the screen."
                } else if got.trim_end() == want {
                    "Yours has a line break at its end: write! adds none."
                } else {
                    "The wind has one decimal, the power has none."
                };
                return Err(differs(&format!("Reading::new({turbine:?}, {wind_ms:?}, {power_kw:?}) prints as another text. {why}"), want, got));
            }
        }
        Ok("Reading now prints for people with {}, and has to_string() for free.".into())
    });
}
