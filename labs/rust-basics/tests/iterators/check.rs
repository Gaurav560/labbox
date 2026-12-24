use ch21_iterators::*;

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
        Ok("map, then sum: one chain, no counter variable.".into())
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
            return Err(differs("The ids of all weak readings of a list, in the order of the list.", ["T12", "T33", "T40", "T44"], got));
        }
        Ok("filter, filter, map, collect: each step says one thing.".into())
    });
}
