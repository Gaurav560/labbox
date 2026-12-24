use ch27_speed::*;

#[test]
fn labbox_checks() {
    task("fast_parse", || {
        let line = String::from("T07,2026-11-24 10:10,12.4,2100");
        let got = turbine_and_power(&line);
        if got.is_none() {
            return Err(fail("the good line \"T07,2026-11-24 10:10,12.4,2100\" gave None. From which side did you cut for the power? After the \
                first comma that is left, the text is \"12.4,2100\", and that is not a number."));
        }
        if got != Some(("T07", 2100.0)) {
            return Err(differs("\"T07,2026-11-24 10:10,12.4,2100\" should give its first field, and its last field as a number.", Some(("T07", 2100.0)), got));
        }
        if got.unwrap().0.as_ptr() != line.as_ptr() {
            return Err(fail("the turbine is right, but it is a copy. It should be a slice of the line itself."));
        }
        let got = turbine_and_power("T12,2026-11-24 10:10,7.5, 140 ");
        if got != Some(("T12", 140.0)) {
            return Err(differs("The power \" 140 \" has spaces around it. They do no harm.", Some(("T12", 140.0)), got));
        }
        let got = turbine_and_power("T07,x,1,22O0");
        if got.is_some() {
            return Err(differs("The power of \"T07,x,1,22O0\" is not a number (there is a letter O in it).", "None", got));
        }
        let got = turbine_and_power("T07");
        if got.is_some() {
            return Err(differs("\"T07\" has no comma at all.", "None", got));
        }
        Ok("The turbine is a slice of the line, and the power is a number: nothing copied.".into())
    });
    task("borrowed_keys", || {
        let text = String::from("T07,a,12,2100\nbroken\nT12,a,7,140\nT07,b,13,2180\n");
        let got = energy_by_turbine(&text);
        let mut ids: Vec<&str> = got.keys().copied().collect();
        ids.sort();
        if ids != ["T07", "T12"] {
            return Err(differs("A good line from T07, then a broken one, then good lines from T12 and T07. The turbines in the map:", ["T07", "T12"], ids));
        }
        let (t07, t12) = (got["T07"], got["T12"]);
        if !close(t07, 713.333) || !close(t12, 23.333) {
            return Err(differs("T07 made 2100 and then 2180 kW, T12 made 140 kW, for ten minutes each. In kWh:", "T07: 713.3, T12: 23.3", format!("T07: {t07:.1}, T12: {t12:.1}")));
        }
        let start = text.as_ptr() as usize;
        if !ids.iter().all(|id| (start..start + text.len()).contains(&(id.as_ptr() as usize))) {
            return Err(fail("the totals are right, but the keys do not point into the text. Use the slice that turbine_and_power gives you, without a copy."));
        }
        Ok("A map whose keys are views into the file's text: no String per line.".into())
    });
}
