use ch05_control_flow::*;

#[test]
fn labbox_checks() {
    task("status", || {
        for (wind, want) in [(0.0, "too calm"), (2.99, "too calm"), (3.0, "generating"), (24.9, "generating"), (25.0, "storm stop"), (40.0, "storm stop")] {
            let got = status(wind);
            if got != want {
                let edge = if wind == 3.0 {
                    " The turbine waits below 3 m/s; at exactly 3 it generates."
                } else if wind == 25.0 {
                    " At exactly 25 m/s the turbine stops already."
                } else {
                    ""
                };
                return Err(differs(&format!("status({wind}) should be {want:?}.{edge}"), want, got));
            }
        }
        Ok("Three answers from one if / else if / else expression, edges included.".into())
    });
    task("hours_generating", || {
        let mut day = [10.0; 24];
        if hours_generating(day) != 24 {
            return Err(differs("A day of steady 10 m/s wind generates in all 24 hours.", 24, hours_generating(day)));
        }
        day[0] = 1.0;
        day[5] = 2.9;
        day[18] = 26.0;
        let got = hours_generating(day);
        if got != 21 {
            return Err(differs("this day has 21 generating hours: two hours are too calm (1.0 and 2.9 m/s) and one is a \
                                storm (26.0 m/s).", 21, got));
        }
        if status(3.0) == "generating" && status(25.0) == "storm stop" {
            [day[7], day[8], day[19]] = [3.0, 3.0, 25.0];
            let got = hours_generating(day);
            if got != 20 {
                return Err(differs("the same day, now with two hours of exactly 3.0 m/s, which count, and one of exactly 25.0 m/s, \
                                    which does not. `status` knows both edges: let it decide about each hour.", 20, got));
            }
        }
        Ok("A for loop over the day's 24 readings, and a mutable counter.".into())
    });
}
