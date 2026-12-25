use ch05_control_flow::*;

#[test]
fn labbox_checks() {
    task("status", || {
        for (wind, want) in [(0.0, "too calm"), (2.99, "too calm"), (3.0, "generating"), (24.9, "generating"), (25.0, "storm stop"), (40.0, "storm stop"),
                             (2.999, "too calm"), (24.999, "generating")] {
            let got = status(wind);
            if got != want {
                let edge = if got.eq_ignore_ascii_case(want) {
                    " Your text differs only in a capital letter. Write it exactly like this."
                } else if wind == 3.0 {
                    " The turbine waits below 3 m/s; at exactly 3 it generates."
                } else if wind == 25.0 {
                    " At exactly 25 m/s the turbine stops already."
                } else if wind == 2.999 || wind == 24.999 {
                    " Compare with the limit itself, 3.0 or 25.0. There is always a number between 24.9 and 25."
                } else if !["too calm", "generating", "storm stop"].contains(&got) {
                    " The three texts are spelled exactly as in the table."
                } else {
                    ""
                };
                return Err(differs(&format!("status({wind}) should be {want:?}.{edge}"), want, got));
            }
        }
        Ok("One answer for every wind speed, and both edges are right.".into())
    });
    task("hours_generating", || {
        let mut day = [10.0; 24];
        trying("hours_generating with a day of 24 hours");
        let got = hours_generating(day);
        if got != 24 {
            let hint = match got {
                0 => " Yours counted no hour. Does it compare with the text that `status` gives, with ==, and does it add to a counter that stands outside \
                      the loop?",
                23 => " One hour is missing. A range like 0..23 ends at 22, and 1..24 leaves out the hour 0.",
                240 => " Yours adds up the wind speeds. Add 1 for each hour that counts.",
                1 => " Yours stopped at the first hour. Is there a `return` inside the loop? It ends the whole function.",
                _ => "",
            };
            return Err(differs(&format!("a day of steady 10 m/s wind generates in all 24 hours.{hint}"), 24, got));
        }
        day[0] = 1.0;
        day[5] = 2.9;
        day[18] = 26.0;
        let got = hours_generating(day);
        if got != 21 {
            let hint = if got == 0 { " Yours ends at the first hour that does not count. `break` leaves the loop; the next hours have to be looked at, too." } else { "" };
            return Err(differs(&format!("this day has 21 generating hours: two hours are too calm (1.0 and 2.9 m/s) and one is a \
                                storm (26.0 m/s).{hint}"), 21, got));
        }
        if status(3.0) == "generating" && status(25.0) == "storm stop" {
            [day[7], day[8], day[19]] = [3.0, 3.0, 25.0];
            let got = hours_generating(day);
            if got != 20 {
                return Err(differs("the same day, now with two hours of exactly 3.0 m/s, which count, and one of exactly 25.0 m/s, \
                                    which does not. `status` knows both edges: let it decide about each hour.", 20, got));
            }
        }
        Ok("All 24 hours looked at, and only the hours that made power were counted.".into())
    });
}
