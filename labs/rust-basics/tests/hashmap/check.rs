use ch14_hashmap::*;

#[test]
fn labbox_checks() {
    task("energy_by_turbine", || {
        let lines = ["T07,a,12.4,2100", "T12,a,7.5,140", "T31,a,13.0,x", "broken", "T07,b,12.9,2180"];
        trying(format!("energy_by_turbine({lines:?})"));
        let got = energy_by_turbine(&lines);
        let mut seen: Vec<String> = got.iter().map(|(id, kwh)| format!("{id}: {kwh:.1}")).collect();
        seen.sort();
        let total = |id: &str| got.get(id).copied().unwrap_or(-1.0);
        let want = "T07: 713.3, T12: 23.3";
        if close(total("T07"), 363.333) {
            return Err(differs("T07 sent two readings, but only the last one is in the map: add to the total, do not replace it.", want, seen.join(", ")));
        }
        if close(total("T07"), 350.0) {
            return Err(differs("only the first reading of T07 is in its total. Is the next one added to it, and does the loop go on after \
                                a broken line?", want, seen.join(", ")));
        }
        if close(total("T07"), 1063.333) {
            return Err(differs("the first reading of each turbine is counted twice. What stands in `or_insert` is the value to start from, before \
                                any reading is added.", want, seen.join(", ")));
        }
        if got.is_empty() {
            return Err(differs("the map is still empty at the end. Did the totals go into another variable, or into a new map inside the loop?",
                               want, seen.join(", ")));
        }
        if !got.contains_key("T07") {
            return Err(differs("the map has no key \"T07\". The key of a total is the id of its turbine.", want, seen.join(", ")));
        }
        if total("T07") == 0.0 {
            return Err(differs("the totals stay 0. Either nothing is added to the place that `or_insert` gives you, or 10 / 60 stands there in \
                                whole numbers: that is 0, because the fraction falls away.", want, seen.join(", ")));
        }
        if close(total("T07"), 4280.0) {
            return Err(differs("the kilowatts are added up as they are, as if every reading had lasted an hour. It is ten minutes: 2100 kW for \
                                ten minutes are 2100 * 10 / 60 = 350 kWh.", want, seen.join(", ")));
        }
        if close(total("T07"), 0.71333) {
            return Err(differs("the totals are a thousand times too small: these are MWh, and the map holds kWh.", want, seen.join(", ")));
        }
        if !close(total("T07"), 713.333) || !close(total("T12"), 23.333) {
            return Err(differs("T07 made 2100 kW and 2180 kW for ten minutes each, T12 made 140 kW for ten minutes. A total is in kWh: \
                                2100 kW for ten minutes are 2100 * 10 / 60 = 350 kWh.", want, seen.join(", ")));
        }
        if got.len() != 2 {
            return Err(differs("Only turbines with a good reading belong in the map: the power of T31 was not a number.", want, seen.join(", ")));
        }
        Ok("One total for each turbine: made at its first reading, and every later one was added to it.".into())
    });
    task("silent_turbines", || {
        let cases: [(&[&str], &[&str], &[&str], &str); 4] = [
            (&["T01", "T02", "T03", "T04"], &["T03", "T01", "T03"], &["T02", "T04"], "T01 and T03 reported, T03 even twice"),
            (&["T04", "T01", "T02"], &["T01"], &["T02", "T04"], "the answer is sorted, even when the farm's list is not"),
            (&["T01"], &["T01"], &[], "every turbine reported"),
            (&["T01"], &["T99"], &["T01"], "T99 is not one of this farm's turbines")];
        for (farm, reported, want, why) in cases {
            trying(format!("silent_turbines({farm:?}, {reported:?})"));
            let got = silent_turbines(farm, reported);
            if got != want {
                let mut sorted = got.clone();
                sorted.sort();
                let why = if let Some(other) = got.iter().find(|id| !farm.contains(&id.as_str())) {
                    format!("{other:?} is not one of the farm's turbines")
                } else if let Some(heard) = got.iter().find(|id| reported.contains(&id.as_str())) {
                    format!("{heard} did report, so it is not silent")
                } else if sorted == want {
                    "these are the right turbines, but they are not sorted from the smallest to the largest".to_string()
                } else if let Some(missing) = want.iter().find(|id| !got.contains(&id.to_string())) {
                    format!("{missing} sent nothing, and it is missing. Your code has to look at every turbine of the farm")
                } else {
                    why.to_string()
                };
                return Err(differs(&format!("silent_turbines({farm:?}, {reported:?}) is wrong: {why}."), want, got));
            }
        }
        Ok("Every silent turbine, sorted. A set answers \"did we hear from it?\" in one step, however many turbines there are.".into())
    });
}
