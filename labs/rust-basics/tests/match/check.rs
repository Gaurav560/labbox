use ch11_match::*;

#[test]
fn labbox_checks() {
    task("describe_status", || {
        let cases = [(Status::Generating { kw: 2500.0 }, "full power", "full power starts at exactly 2,500 kW"),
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
                return Err(differs(&format!("describe({status:?}) returns another text: {why}."), want, got));
            }
        }
        Ok("A guard for full power, a range for urgent faults, and every case covered.".into())
    });
    task("parse_line", || {
        trying("parse_line(\"T07,2026-11-24 10:10,12.4,2100\")");
        let good = parse_line("T07,2026-11-24 10:10,12.4,2100");
        let want = Reading { turbine: "T07".into(), time: "2026-11-24 10:10".into(), wind_ms: 12.4, power_kw: 2100.0 };
        if good.as_ref() != Some(&want) {
            return Err(differs("A good line gives Some(...) with the whole Reading.", Some(&want), good.as_ref()));
        }
        let broken = [("T07,2026-11-24 10:20,12.9", "it has only three fields"), ("T07,x,windy,2180", "its wind is not a number"),
                      ("T07,x,13.4,22O0", "its power has a letter O in it"), ("", "it is empty"), ("T07,x,13.4,2150,ok", "it has five fields")];
        for (bad, why) in broken {
            trying(format!("parse_line({bad:?})"));
            if let Some(got) = parse_line(bad) {
                return Err(differs(&format!("parse_line({bad:?}) should be None: {why}."), "None", Some(got)));
            }
        }
        Ok("Broken lines become None instead of a panic: Windwatch keeps running.".into())
    });
}
