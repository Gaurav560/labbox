use ch03_types::*;

#[test]
fn labbox_checks() {
    task("energy_kwh", || {
        for (p, m, want) in [(2100, 10, 350.0), (2500, 1440, 60000.0), (40, 45, 30.0), (40, 20, 40.0 * 20.0 / 60.0)] {
            let got = energy_kwh(p, m);
            if !close(got, want) {
                let hint = if close(got, (p * m) as f64) {
                    " Yours counts minutes as hours: an hour has 60 minutes."
                } else if got == got.trunc() && want != want.trunc() {
                    " It came out whole: turn the numbers into f64 before you divide, or the fraction is lost."
                } else {
                    ""
                };
                return Err(differs(&format!("{p} kW for {m} minutes is {want:.2} kWh.{hint}"), want, got));
            }
        }
        Ok("u32 to f64 with `as`, then floating-point maths: 2100 kW for 10 minutes is 350 kWh.".into())
    });
    task("describe", || {
        for (reading, want) in [((7, 12.43, 2100), "T07: 12.4 m/s, 2100 kW"), ((31, 24.96, 2500), "T31: 25.0 m/s, 2500 kW")] {
            let got = describe(reading);
            if got != want {
                let hint = if got.starts_with("T7") {
                    " The turbine number needs two digits."
                } else if got.contains("12.43") || got.contains("24.96") {
                    " Round the wind to one decimal."
                } else if got.contains(": 25 m/s") || got.contains("24.9 ") {
                    " Let the format round the wind to one decimal, and it stays 25.0."
                } else {
                    ""
                };
                return Err(differs(&format!("describe({reading:?}) gives another text.{hint}"), want, got));
            }
        }
        Ok("A tuple taken apart into three names, and formatted with padding and rounding.".into())
    });
}
