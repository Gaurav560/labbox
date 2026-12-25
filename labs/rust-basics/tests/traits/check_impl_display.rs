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
                } else if got.contains('"') {
                    "{:?} prints a text with its quotes, and {} prints it plain."
                } else if got.contains(" 2499 kW") {
                    "Both numbers are rounded, so 2499.6 becomes 2500. `as` only cuts the fraction off."
                } else if !got.contains(&want[5..13]) || !got.contains(&want[want.len() - 8..]) {
                    "The wind has one decimal, the power has none."
                } else {
                    "Compare the two texts sign by sign. The colon, the comma and the spaces count too."
                };
                return Err(differs(&format!("Reading::new({turbine:?}, {wind_ms:?}, {power_kw:?}) prints as another text. {why}"), want, got));
            }
        }
        Ok("Reading now prints for people with {}, and has to_string() for free.".into())
    });
}
