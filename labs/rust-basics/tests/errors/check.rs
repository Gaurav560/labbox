use ch15_errors::*;

#[test]
fn labbox_checks() {
    task("number", || {
        trying("number(\" 12.4 \", \"wind speed\")");
        let got = number(" 12.4 ", "wind speed");
        if got != Ok(12.4) {
            return Err(differs("number(\" 12.4 \", \"wind speed\") should be Ok: spaces around a number do no harm.", Ok::<f64, String>(12.4), got));
        }
        for (field, what) in [("windy", "wind speed"), ("22O0", "power")] {
            let want: Result<f64, String> = Err(format!("{what} is not a number: \"{field}\""));
            trying(format!("number({field:?}, {what:?})"));
            let got = number(field, what);
            if got != want {
                return Err(differs(&format!("number({field:?}, {what:?}) should be this Err, letter by letter."), want, got));
            }
        }
        Ok("Ok with the value, or Err with a message a person can act on.".into())
    });
    task("parse_reading", || {
        let want: Result<Reading, String> = Ok(Reading { turbine: "T07".into(), wind_ms: 12.4, power_kw: 2100.0 });
        trying("parse_reading(\"T07,10:10,12.4,2100\")");
        let got = parse_reading("T07,10:10,12.4,2100");
        if got != want {
            return Err(differs("A good line gives Ok(...) with the whole Reading.", want, got));
        }
        for (line, message, why) in [("T07,10:20,12.9", "expected 4 fields, found 3", "the lines above your code do this"),
                                     ("T07,10:30,windy,2180", "wind speed is not a number: \"windy\"", "pass on the error of the wind"),
                                     ("T07,10:50,13.4,22O0", "power is not a number: \"22O0\"", "pass on the error of the power"),
                                     ("T07,11:10,windy,22O0", "wind speed is not a number: \"windy\"", "the first error is the one to pass on")] {
            let want: Result<Reading, String> = Err(message.to_string());
            trying(format!("parse_reading({line:?})"));
            let got = parse_reading(line);
            if got != want {
                return Err(differs(&format!("parse_reading({line:?}) gives another answer: {why}."), want, got));
            }
        }
        Ok("? passed each error up the moment it happened: no unwrap, no panic.".into())
    });
}
