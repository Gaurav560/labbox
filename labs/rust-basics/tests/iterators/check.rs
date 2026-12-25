use ch21_iterators::*;

/// The code of one function in the learner's src/lib.rs, without comments and texts.
fn code_of(function: &str) -> String {
    let source = std::fs::read_to_string("src/lib.rs").unwrap_or_default();
    let (mut code, mut rest) = (String::new(), source.as_str());
    while let Some(c) = rest.chars().next() {
        let end = if rest.starts_with("//") {
            rest.find('\n').unwrap_or(rest.len())
        } else if rest.starts_with("/*") {
            rest.find("*/").map_or(rest.len(), |i| i + 2)
        } else if c == '"' {
            rest[1..].find('"').map_or(rest.len(), |i| i + 2)
        } else {
            code.push(c);
            c.len_utf8()
        };
        rest = &rest[end..];
    }
    let Some(start) = code.find(&format!("fn {function}(")) else { return String::new() };
    let mut open = 0;
    for (i, c) in code[start..].char_indices() {
        open += (c == '{') as i32 - (c == '}') as i32;
        if c == '}' && open == 0 {
            return code[start..=start + i].to_string();
        }
    }
    code[start..].to_string()
}

/// Is there a loop in this code, a call of the loop below it, or a variable that is counted up?
fn counts_by_hand(code: &str) -> bool {
    let has = |word: &str| code.split(|c: char| !c.is_alphanumeric() && c != '_').any(|w| w == word);
    has("for") || has("while") || has("loop") || has("total_energy_loop") || (code.contains("let mut ") && code.contains("+="))
}

#[test]
fn labbox_checks() {
    task("total_energy", || {
        for (powers, want, why) in [(vec![2100.0, 1450.0], 0.591667, "2100 kW and 1450 kW for ten minutes each are 591.67 kWh, and 1,000 kWh are one MWh"),
                                    (vec![2100.0], 0.35, "2100 kW for ten minutes are 350 kWh, and 1,000 kWh are one MWh"), (vec![], 0.0, "no readings, no energy")] {
            let log: Vec<Reading> = powers.iter().map(|kw| Reading::new("T07", 12.4, *kw)).collect();
            let got = total_energy_mwh(&log);
            if !close(got, want) {
                return Err(differs(&format!("total_energy_mwh for readings of {powers:?} kW: {why}."), want, got));
            }
        }
        if counts_by_hand(&code_of("total_energy_mwh")) {
            return Err(fail("the total is right, but it comes from a loop or a counter variable. This task asks for one chain: take the \
                readings, turn each one into its energy, and add up what arrives."));
        }
        Ok("One chain, no counter variable: the readings go in, and one number comes out.".into())
    });
    task("weak_turbines", || {
        // turbine, wind, power, weak?, why
        let cases = [("T07", 12.4, 2100.0, false, "2100 kW is not below 2,000"), ("T12", 13.0, 1450.0, true, "strong wind and little power"),
                     ("T19", 11.9, 900.0, false, "11.9 m/s is not strong wind yet"), ("T31", 26.0, 0.0, false, "26 m/s is a storm, and the turbine has stopped"),
                     ("T33", 24.0, 1999.0, true, "24 m/s is still below 25, and 1999 kW below 2,000"), ("T40", 12.0, 1500.0, true, "exactly 12 m/s is strong wind"),
                     ("T41", 25.0, 0.0, false, "exactly 25 m/s is a storm"), ("T42", 14.0, 2000.0, false, "exactly 2,000 kW is not below 2,000"),
                     ("T44", 13.0, 0.0, true, "it makes nothing in strong wind, and 0 kW is below 2,000, too")];
        for (turbine, wind, kw, weak, why) in cases {
            let one = [Reading::new(turbine, wind, kw)];
            let want = if weak { vec![turbine] } else { vec![] };
            let got = weak_in_strong_wind(&one);
            if got != want {
                return Err(differs(&format!("weak_in_strong_wind for one reading, {turbine} with {kw} kW at {wind} m/s: {why}."), want, got));
            }
        }
        let all: Vec<Reading> = cases.iter().map(|c| Reading::new(c.0, c.1, c.2)).collect();
        let got = weak_in_strong_wind(&all);
        if got != ["T12", "T33", "T40", "T44"] {
            return Err(differs("a list gives the ids of all its weak readings. One that stands further down is missing: does the chain end too early, \
                                at the first reading that fits, or at the first one that does not?", ["T12", "T33", "T40", "T44"], got));
        }
        let log = [Reading::new("T44", 13.0, 0.0), Reading::new("T12", 13.0, 1450.0), Reading::new("T12", 13.5, 1300.0)];
        let got = weak_in_strong_wind(&log);
        if got != ["T44", "T12", "T12"] {
            return Err(differs("three weak readings, of T44, T12 and T12 again, give three ids, in the order of the list: not sorted, and T12 twice.",
                               ["T44", "T12", "T12"], got));
        }
        Ok("Strong wind, little power, no storm: the right ids, in the order of the list.".into())
    });
}
