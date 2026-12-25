use ch03_types::*;

#[test]
fn labbox_checks() {
    task("energy_kwh", || {
        for (p, m, want) in [(2100, 10, 350.0), (2500, 1440, 60000.0), (40, 45, 30.0), (40, 20, 40.0 * 20.0 / 60.0), (100_000, 43_200, 72_000_000.0)] {
            trying(format!("energy_kwh({p}, {m})"));
            let got = energy_kwh(p, m);
            if !close(got, want) {
                let hint = if close(got, p as f64 * m as f64) {
                    " Yours counts minutes as hours: an hour has 60 minutes."
                } else if got == 0.0 {
                    " In whole numbers 10 / 60 is 0. Turn them into f64 before you divide."
                } else if got == got.trunc() && want != want.trunc() {
                    " It came out whole: turn the numbers into f64 before you divide, and do not round, or the fraction is lost."
                } else if (got - want).abs() < 0.1 {
                    " Yours is rounded. Give back the number with its whole fraction. Rounding belongs to the text, not to the calculation."
                } else {
                    " First make hours out of the minutes. The energy is the power times these hours."
                };
                return Err(differs(&format!("{p} kW for {m} minutes gives another energy.{hint}"), want, got));
            }
        }
        Ok("2100 kW for 10 minutes is 350 kWh, and 40 kW for 20 minutes keep their fraction: 13.333... kWh.".into())
    });
    task("describe", || {
        for (reading, want, wind) in [
            ((7, 12.43, 2100), "T07: 12.4 m/s, 2100 kW", " 12.4 m/s"),
            ((31, 24.96, 2500), "T31: 25.0 m/s, 2500 kW", " 25.0 m/s"),
            ((12, 3.21, 40), "T12: 3.2 m/s, 40 kW", " 3.2 m/s"),
        ] {
            let got = describe(reading);
            if got != want {
                let hint = if got.is_empty() {
                    " An empty text came back. println! only shows a text. The function has to give it back."
                } else if got.contains('{') {
                    " Only `format!` fills the gaps { }. In plain quotes they stay as they are."
                } else if !got.starts_with(&want[..3]) {
                    " It begins with a T and the turbine number in two digits, filled up with a zero."
                } else if got.contains(" 2100 m/s") {
                    " The wind and the power have changed places. The tuple holds the turbine, the wind and the power, in this order."
                } else if got.contains("12.43 m/s") || got.contains("24.96 m/s") {
                    " Round the wind to one decimal."
                } else if got.contains(" 25 m/s") || got.contains(" 24.9 m/s") {
                    " Let the format round the wind to one decimal, and it stays 25.0."
                } else if got.contains(wind) && !got.ends_with(&want[want.len() - 7..]) {
                    " The power stands there as it is, after a comma and a space."
                } else {
                    " Compare the two texts sign by sign. The colon, the comma and the spaces count too."
                };
                return Err(differs(&format!("describe({reading:?}) gives another text.{hint}"), want, got));
            }
        }
        Ok("Two digits for the turbine, one decimal for the wind, and the power as it is.".into())
    });
}
