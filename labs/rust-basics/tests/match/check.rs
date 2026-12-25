use ch11_match::*;

#[test]
fn labbox_checks() {
    task("describe_status", || {
        let cases = [(Status::Generating { kw: 2500.0 }, "full power", "full power starts at exactly 2,500 kW"),
                     (Status::Generating { kw: 2612.5 }, "full power", "2,500 kW or more is full power"),
                     (Status::Generating { kw: 2499.0 }, "generating 2499 kW", "full power starts at 2,500 kW, not before"),
                     (Status::Generating { kw: 1312.4 }, "generating 1312 kW", "the power, without decimals"),
                     (Status::Fault(512), "fault 512: send the crew now", "500 to 599 is urgent"),
                     (Status::Fault(500), "fault 500: send the crew now", "500 itself is urgent"),
                     (Status::Fault(599), "fault 599: send the crew now", "599 itself is urgent"),
                     (Status::Fault(600), "fault 600: check at the next visit", "600 is not urgent any more"),
                     (Status::Fault(499), "fault 499: check at the next visit", "499 is not urgent yet"),
                     (Status::Fault(204), "fault 204: check at the next visit", "only 500 to 599 is urgent"),
                     (Status::Calm, "waiting for wind", "this arm was there already"),
                     (Status::StormStop, "stopped for the storm", "this arm was there already")];
        for (status, want, why) in cases {
            let got = describe(&status);
            if got != want {
                let letters = |s: &str| s.chars().filter(|c| c.is_alphabetic()).collect::<String>().to_lowercase();
                let number = |s: &str| s.chars().filter(|c| c.is_ascii_digit() || *c == '.').collect::<String>();
                let why = if got.eq_ignore_ascii_case(want) {
                    "it differs only in a capital letter"
                } else if letters(&got) + "kw" == letters(want) {
                    "the unit is missing, `kW`"
                } else if want.contains(got.trim()) {
                    "a part of the sentence is missing"
                } else if letters(&got) != letters(want) {
                    why
                } else if number(&got).is_empty() && !number(want).is_empty() {
                    "the words are right, and the number is missing"
                } else if number(&got).starts_with(number(want).as_str()) && number(&got).contains('.') {
                    "the power stands in it with its decimals, and the sentence has none"
                } else if number(&got) != number(want) {
                    "the words are right, and the number is not the one of this turbine"
                } else {
                    "the words and the number are right, but a space or a sign is not"
                };
                return Err(differs(&format!("describe({status:?}) returns another text: {why}."), want, got));
            }
        }
        Ok("Every status has its sentence, and the edges are right: 2,500 kW, and the codes 500 and 599.".into())
    });
    task("parse_line", || {
        for (line, turbine, wind_ms, power_kw) in [("T07,2026-11-24 10:10,12.4,2100", "T07", 12.4, 2100.0), ("T12,2026-11-24 10:10,3,60.5", "T12", 3.0, 60.5)] {
            trying(format!("parse_line({line:?})"));
            let got = parse_line(line);
            let want = Some(Reading { turbine: turbine.into(), time: "2026-11-24 10:10".into(), wind_ms, power_kw });
            if got != want {
                let why = match &got {
                    None => "It is a good line, and your function gives None. Its wind and its power are decimal numbers, f64.",
                    Some(r) if r.turbine != turbine || r.time != "2026-11-24 10:10" => "The turbine is the first part of the line, and the time the second.",
                    Some(r) if r.wind_ms != wind_ms => "The wind is the third part of the line.",
                    Some(_) => "The power is the fourth part of the line.",
                };
                return Err(differs(&format!("parse_line({line:?}) gives another answer. {why}"), want, got));
            }
        }
        let broken = [("T07,2026-11-24 10:20,12.9", "it has only three fields"), ("T07,x,windy,2180", "its wind is not a number"),
                      ("T07,x,13.4,22O0", "its power has a letter O in it"), ("", "it is empty"), ("T07,x,13.4,2150,ok", "it has five fields")];
        for (bad, why) in broken {
            trying(format!("parse_line({bad:?})"));
            if let Some(got) = parse_line(bad) {
                return Err(differs(&format!("parse_line({bad:?}) should be None: {why}."), None::<Reading>, Some(got)));
            }
        }
        Ok("Broken lines become None instead of a panic: Windwatch keeps running.".into())
    });
}
