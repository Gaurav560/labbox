use ch02_variables::*;

/// Is the constant used outside the line that makes it? A comment does not count.
fn uses_the_constant() -> bool {
    let code = include_str!("../src/lib.rs").lines().map(|line| line.split("//").next().unwrap_or(""));
    code.map(|line| line.matches("RATED_POWER_KW").count()).sum::<usize>() > 1
}

#[test]
fn labbox_checks() {
    task("capacity_mw", || {
        let got = (capacity_mw(40), capacity_mw(1), capacity_mw(0));
        if got == (0, 0, 0) {
            return Err(differs("capacity_mw(40) gives 0. In whole numbers 40 / 1_000 is 0, so dividing first loses \
                                everything. Multiply first, then divide.", 100, got.0));
        }
        if got != (100, 2, 0) {
            return Err(differs("capacity_mw should give 100 MW for 40 turbines, 2 for one turbine (2.5 without its \
                                fraction) and 0 for none.", (100, 2, 0), got));
        }
        if !uses_the_constant() {
            return Err(fail("the numbers are right, but your calculation does not use RATED_POWER_KW. Write the name instead of the number: \
                             when the turbines change one day, only the constant has to change."));
        }
        Ok("40 turbines of 2,500 kW: 100 MW. The constant did the remembering.".into())
    });
    task("wind_speed", || {
        for (text, want) in [("12.5 m/s", 12.5), ("  3.2m/s ", 3.2), ("25 m/s", 25.0), (" 0.4 m/s", 0.4)] {
            trying(format!("wind_speed({text:?})"));
            let got = wind_speed(text);
            if !close(got, want) {
                return Err(differs(&format!("wind_speed({text:?}) should be the number {want}."), want, got));
            }
        }
        Ok("From text to a number: first the spaces went, then the unit, and what was left could be parsed.".into())
    });
}
