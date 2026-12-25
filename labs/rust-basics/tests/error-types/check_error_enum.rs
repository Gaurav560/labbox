use ch16_error_types::*;

#[test]
fn labbox_checks() {
    task("error_enum", || {
        for (kw, want) in [(9999.0, "power 9999 kW is more than the turbine's 2500 kW"), (3000.0, "power 3000 kW is more than the turbine's 2500 kW")] {
            let got = ReadingError::TooMuchPower { kw }.to_string();
            if got != want {
                let why = if got.contains("9999") && kw != 9999.0 { " The first number has to come from the field: its name stands in curly brackets." } else { "" };
                return Err(differs(&format!("the message of TooMuchPower {{ kw: {kw:?} }} is another text. It comes from the #[error(\"...\")] line \
                    above the variant.{why}"), want, got));
            }
        }
        for (line, kw) in [("T12,10:30,8.1,9999", 9999.0), ("T12,10:40,8.1,2500.5", 2500.5)] {
            let want: Result<Reading, ReadingError> = Err(ReadingError::TooMuchPower { kw });
            trying(format!("parse_reading({line:?})"));
            let got = parse_reading(line);
            if got != want {
                return Err(differs(&format!("parse_reading({line:?}) should refuse the line: it is more than 2,500 kW."), want, got));
            }
        }
        trying("parse_reading(\"T12,10:30,12.1,2500\")");
        let got = parse_reading("T12,10:30,12.1,2500");
        let want: Result<Reading, ReadingError> = Ok(Reading { turbine: "T12".into(), wind_ms: 12.1, power_kw: 2500.0 });
        if got != want {
            return Err(differs("exactly 2,500 kW is allowed: only more than that is a glitch.", want, got));
        }
        for (line, want) in [("T12,10:30", "expected 4 fields, found 2"), ("T12,10:30,8.1,99x9", "power is not a number: \"99x9\""),
                             ("T12,10:30,windy,9999", "wind speed is not a number: \"windy\"")] {
            trying(format!("parse_reading({line:?})"));
            let (got, want) = (parse_reading(line).map_err(|e| e.to_string()), Err(want.to_string()));
            if got != want {
                return Err(differs(&format!("parse_reading({line:?}) gave another error before your change, and it should still give that one."), want, got));
            }
        }
        Ok("A new kind of error, with its own message, that callers can match on.".into())
    });
}
