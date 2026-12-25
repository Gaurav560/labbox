use ch08_slices_and_strings::*;

#[test]
fn labbox_checks() {
    task("turbine_id", || {
        for (line, want) in [("T07,2026-11-24 10:10,12.4,2100", "T07"), ("T31,x", "T31"), ("T12", "T12"), (",empty", "")] {
            trying(format!("turbine_id({line:?})"));
            let got = turbine_id(line);
            if got != want {
                return Err(differs(&format!("turbine_id({line:?}) should be the text before the first comma, or the whole line \
                                             when it has no comma."), want, got));
            }
        }
        let line = String::from("T09,a,b,c");
        let id = turbine_id(&line);
        if id.as_ptr() != line.as_ptr() {
            return Err(fail("the text is right, but it is a copy. Give back a slice of the line itself."));
        }
        Ok("A view into the line itself: no copy, and the compiler knows it lives as long as the line.".into())
    });
    task("last_hour", || {
        let day: Vec<f64> = (1..=12).map(|i| i as f64).collect();
        for n in [10, 12] {
            trying(format!("last_hour with {n} readings"));
            let got = last_hour(&day[..n]);
            if got != &day[n - 6..n] {
                let why = if got.len() != 6 && got.last() == Some(&day[n - 1]) {
                    format!(" Yours has {} readings.", got.len())
                } else if got.last() != Some(&day[n - 1]) {
                    " The newest reading stands at the end of the list, and it has to be the last one in yours, too.".to_string()
                } else {
                    String::new()
                };
                return Err(differs(&format!("of {n} readings, the last hour is the last six.{why}"), &day[n - 6..n], got));
            }
        }
        trying("last_hour(&[1.0, 2.0, 3.0])");
        let got = last_hour(&day[..3]);
        if got != &[1.0, 2.0, 3.0][..] {
            return Err(differs("with fewer than six readings, last_hour gives all of them.", &day[..3], got));
        }
        trying("last_hour(&[])");
        if !last_hour(&[]).is_empty() || last_hour(&day[..6]).len() != 6 {
            return Err(fail("an empty list has an empty last hour, and a list of six readings comes back whole."));
        }
        Ok("Slices of slices: the last hour, and no panic when there is less than an hour.".into())
    });
}
