use ch15_errors::*;

#[test]
fn labbox_checks() {
    task("number", || {
        for (field, why) in [("12.4", "it is a decimal number, an f64"), (" 12.4 ", "spaces around a number do no harm")] {
            trying(format!("number({field:?}, \"wind speed\")"));
            let got = number(field, "wind speed");
            if got != Ok(12.4) {
                return Err(differs(&format!("number({field:?}, \"wind speed\") should be Ok: {why}."), Ok::<f64, String>(12.4), got));
            }
        }
        trying("number(\"-12.5\", \"power\")");
        let got = number("-12.5", "power");
        if got != Ok(-12.5) {
            return Err(differs("number(\"-12.5\", \"power\") should be Ok: an idle turbine takes a little power from the grid, so a number can be \
                                below zero. `parse` knows best what a number is.", Ok::<f64, String>(-12.5), got));
        }
        for (field, what) in [("windy", "wind speed"), ("22O0", "power"), ("", "power")] {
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
            let why = match &got {
                Ok(r) if r.turbine != "T07" => "Its turbine is the first part of the line, `parts[0]`.",
                Ok(r) if r.wind_ms != 12.4 => "Its wind is the third part of the line, `parts[2]`.",
                Ok(_) => "Its power is the fourth part of the line, `parts[3]`.",
                Err(_) => "This line is good, and your function gives an error.",
            };
            return Err(differs(&format!("parse_reading(\"T07,10:10,12.4,2100\") should give Ok(...) with the whole Reading. {why}"), want, got));
        }
        for (line, message, why) in [("T07,10:20,12.9", "expected 4 fields, found 3", "the lines above your code do this"),
                                     ("T07,10:20,12.9,2180,ok", "expected 4 fields, found 5", "the lines above your code do this"),
                                     ("T07,10:30,windy,2180", "wind speed is not a number: \"windy\"", "pass on the error that `number` gives for the field \"wind speed\""),
                                     ("T07,10:50,13.4,22O0", "power is not a number: \"22O0\"", "pass on the error that `number` gives for the field \"power\""),
                                     ("T07,11:10,windy,22O0", "wind speed is not a number: \"windy\"", "the first error is the one to pass on")] {
            let want: Result<Reading, String> = Err(message.to_string());
            trying(format!("parse_reading({line:?})"));
            let got = parse_reading(line);
            if got != want {
                return Err(differs(&format!("parse_reading({line:?}) gives another answer: {why}."), want, got));
            }
        }
        Ok("Each error went up to the caller the moment it happened: no unwrap, no panic.".into())
    });
}
