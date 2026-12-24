use ch04_functions::*;

#[test]
fn labbox_checks() {
    task("tip_speed", || {
        for (rpm, blade, want) in [(12.0, 50.0, 62.832), (15.5, 50.0, 81.158), (8.0, 40.0, 33.510)] {
            let got = tip_speed(rpm, blade);
            if !close(got, want) {
                let hint = if close(got / 60.0, want) {
                    " Yours is in metres per minute. A minute has 60 seconds."
                } else if close(got * 2.0, want) {
                    " Yours is half of that: the way around a circle is 2 times PI times the radius."
                } else {
                    ""
                };
                return Err(differs(&format!("tip_speed({rpm}, {blade}) should be about {want:.1} m/s.{hint}"), want, got));
            }
        }
        Ok("12 rpm with 50 m blades: the tip moves at 62.8 m/s, about 226 km/h.".into())
    });
    task("capacity_factor", || {
        for (made, want) in [(612.0, 34.0), (1080.0, 60.0), (1800.0, 100.0)] {
            let got = capacity_factor(made, 2500.0, 720.0);
            if !close(got, want) {
                let hint = if close(got * 100.0, want) {
                    " Yours is the share, a number from 0 to 1. A percentage is 100 times that."
                } else if close(got * 1_000.0, want) || close(got / 1_000.0, want) {
                    " Kilowatt-hours and megawatt-hours are mixed: max_energy_mwh gives MWh."
                } else {
                    ""
                };
                return Err(differs(&format!("{made} MWh of the 1800 MWh a turbine can make in 720 hours is {want} percent.{hint}"), want, got));
            }
        }
        Ok("One function calling another: 612 MWh of a possible 1,800 is a 34% capacity factor.".into())
    });
}
