use ch20_closures::*;

#[test]
fn labbox_checks() {
    task("below", || {
        let rule = below(200.0);
        let cases = [(7.5, 140.0, true, "good wind and too little power"), (7.5, 250.0, false, "250 kW is not below the limit"),
                     (5.0, 50.0, false, "at 5 m/s the wind is too weak to complain"), (12.0, 199.9, true, "199.9 kW is below the limit"),
                     (6.0, 140.0, true, "exactly 6 m/s counts as good wind"), (7.5, 200.0, false, "exactly the limit is not below it"),
                     (7.5, 0.0, true, "a turbine that stands still in a good wind is below every limit")];
        for (wind, kw, want, why) in cases {
            let got = rule(&Reading::new("T", wind, kw));
            if got != want {
                return Err(differs(&format!("The rule below(200.0), for {kw} kW at {wind} m/s: {why}."), want, got));
            }
        }
        let tight = below(100.0);
        let got = (tight(&Reading::new("T", 7.5, 140.0)), tight(&Reading::new("T", 7.5, 90.0)));
        if got != (false, true) {
            return Err(differs("The rule below(100.0), for 140 kW and for 90 kW at 7.5 m/s: each rule remembers its own limit.", (false, true), got));
        }
        Ok("A function that returns a function: each rule remembers its own limit.".into())
    });
    task("alerts", || {
        let readings = vec![Reading::new("T07", 12.4, 2100.0), Reading::new("T12", 7.5, 140.0)];
        let rules: Vec<(&str, Box<dyn Fn(&Reading) -> bool>)> = vec![
            ("low power", Box::new(|r: &Reading| r.power_kw < 200.0)),
            ("windy", Box::new(|r: &Reading| r.wind_ms > 7.0)),
        ];
        let got = alerts(&readings, &rules);
        let want = vec!["T07: windy".to_string(), "T12: low power".to_string(), "T12: windy".to_string()];
        if got != want {
            let (mut a, mut b) = (got.clone(), want.clone());
            a.sort();
            b.sort();
            let why = if a == b {
                "The lines are right, but in another order: all the alerts of one reading come together, then those of the next reading.".to_string()
            } else if got.contains(&"T07: low power".to_string()) {
                "T07 makes 2100 kW, so \"low power\" is not true for it. A line is for a rule that is true.".to_string()
            } else if let (true, Some(missing)) = (got.iter().all(|line| want.contains(line)), want.iter().find(|line| !got.contains(line))) {
                format!("the line {missing:?} is missing. Your code has to try every rule on every reading, down to the last one of both.")
            } else {
                "There is one line for each rule that is true. It looks like \"T12: low power\": the turbine, a colon, a space, and the name of the rule.".to_string()
            };
            return Err(differs(&why, &want, &got));
        }
        Ok("Rules as data: a list of boxed closures, called like functions.".into())
    });
}
