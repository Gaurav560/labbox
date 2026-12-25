use ch27_speed::*;

#[test]
fn labbox_checks() {
    task("fast_parse", || {
        let line = String::from("T07,2026-11-24 10:10,12.4,2100");
        let read = |line: &'static str| {
            trying(format!("turbine_and_power({line:?})"));
            turbine_and_power(line)
        };
        trying(format!("turbine_and_power({line:?})"));
        let got = turbine_and_power(&line);
        if got.is_none() {
            return Err(fail(if source("lib.rs").contains("rfind") {
                "the good line \"T07,2026-11-24 10:10,12.4,2100\" gave None. `rfind` gives the place of the last comma itself. The number begins one \
                 place behind it."
            } else {
                "the good line \"T07,2026-11-24 10:10,12.4,2100\" gave None, so the text that you parse is not \"2100\". From which side did you \
                 cut for the power? Behind the next comma from the left stands \"12.4,2100\", and that is not a number."
            }));
        }
        if got != Some(("T07", 2100.0)) {
            return Err(differs("\"T07,2026-11-24 10:10,12.4,2100\" should give its first field, and its last field as a number.", Some(("T07", 2100.0)), got));
        }
        if got.unwrap().0.as_ptr() != line.as_ptr() {
            return Err(fail("the turbine is right, but it is a copy. It should be a slice of the line itself."));
        }
        let got = read("T12,2026-11-24 10:10,7.5, 140 ");
        if got != Some(("T12", 140.0)) {
            return Err(differs("The power \" 140 \" has spaces around it. They do no harm.", Some(("T12", 140.0)), got));
        }
        let got = read("T07,x,1,22O0");
        if got.is_some() {
            return Err(differs("The power of \"T07,x,1,22O0\" is not a number (there is a letter O in it).", "None", got));
        }
        for line in ["T07", "2100"] {
            let got = read(line);
            if got.is_some() {
                return Err(differs(&format!("{line:?} has no comma at all, so there is no turbine in front of it, and no power behind it."), "None", got));
            }
        }
        Ok("The turbine is a slice of the line, and the power is a number: nothing copied.".into())
    });
    task("borrowed_keys", || {
        let text = String::from("T07,a,12,2100\nbroken\nT12,a,7,140\nT07,b,13,2180\n");
        trying(format!("energy_by_turbine({text:?})"));
        let got = energy_by_turbine(&text);
        let mut ids: Vec<&str> = got.keys().copied().collect();
        ids.sort();
        if ids != ["T07", "T12"] {
            let why = if ids.len() < 2 { " One is missing. Is the map made once, above the loop, and does the loop go on after a broken line?" } else { "" };
            return Err(differs(&format!("A good line from T07, then a broken one, then good lines from T12 and T07. The turbines in the map have to be \
                                         T07 and T12.{why}"), ["T07", "T12"], ids));
        }
        let (t07, t12) = (got["T07"], got["T12"]);
        if !close(t07, 713.333) || !close(t12, 23.333) {
            let why = if t07 == 0.0 {
                "The totals stay 0. In whole numbers 10 / 60 is 0, because the fraction falls away."
            } else if close(t07, 0.71333) {
                "These are MWh, a thousand times too small. The map holds kWh."
            } else if close(t07, 363.333) || close(t07, 350.0) {
                "Only one of the two readings of T07 is in its total. Every line of the text counts, also the first one, and each is added to the total."
            } else {
                "T07 made 2100 and then 2180 kW, T12 made 140 kW, for ten minutes each. In kWh, that is 2100 * 10 / 60 = 350 for the first line."
            };
            return Err(differs(why, "T07: 713.3, T12: 23.3", format!("T07: {t07:.1}, T12: {t12:.1}")));
        }
        let start = text.as_ptr() as usize;
        if !ids.iter().all(|id| (start..start + text.len()).contains(&(id.as_ptr() as usize))) {
            return Err(fail("the totals are right, but the keys do not point into the text. Use the slice that turbine_and_power gives you, without a copy."));
        }
        Ok("A map whose keys are views into the file's text: no String per line.".into())
    });
}
