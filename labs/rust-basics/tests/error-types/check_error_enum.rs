use ch16_error_types::*;

#[test]
fn labbox_checks() {
    task("error_enum", || {
        let want = "power 9999 kW is more than the turbine's 2500 kW";
        let got = ReadingError::TooMuchPower { kw: 9999.0 }.to_string();
        if got != want {
            return Err(differs("The message of TooMuchPower { kw: 9999.0 } is another text. It comes from the #[error(\"...\")] line above the variant.", want, got));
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
        if got.is_err() {
            return Err(differs("Exactly 2,500 kW is allowed: only more than that is a glitch.", "Ok(...)", got));
        }
        for (line, want) in [("T12,10:30", "expected 4 fields, found 2"), ("T12,10:30,8.1,99x9", "power is not a number: \"99x9\"")] {
            trying(format!("parse_reading({line:?})"));
            let got = parse_reading(line).map_err(|e| e.to_string());
            if got != Err(want.to_string()) {
                return Err(differs(&format!("parse_reading({line:?}) worked before your change; it should still give this error."), want, got));
            }
        }
        Ok("A new kind of error, with its own message, that callers can match on.".into())
    });
}
