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
                } else if (got - want).abs() < 0.5 {
                    " Yours is close to it. Use the exact `PI` from the top of the file, and do not round."
                } else if (got - want / 2.0 * blade).abs() < 0.1 {
                    " Yours takes the area of the circle. The tip travels along its edge, and that is 2 times PI times the radius."
                } else if (got - want * 3.6).abs() < 0.1 {
                    " Yours is in kilometres per hour."
                } else {
                    " One turn is 2 times PI times the blade, in metres. There are rotor_rpm such turns in 60 seconds."
                };
                return Err(differs(&format!("tip_speed({rpm}, {blade}) should be about {want:.1} m/s.{hint}"), want, got));
            }
        }
        Ok("12 rpm with 50 m blades: the tip moves at 62.8 m/s, about 226 km/h.".into())
    });
    task("capacity_factor", || {
        for (made, want) in [(612.0, 34.0), (1080.0, 60.0), (1800.0, 100.0), (600.0, 600.0 / 1800.0 * 100.0)] {
            let got = capacity_factor(made, 2500.0, 720.0);
            if !close(got, want) {
                let hint = if close(got * 100.0, want) {
                    " Yours is the share, a number from 0 to 1. A percentage is 100 times that."
                } else if close(got * 1_000.0, want) || close(got / 1_000.0, want) {
                    " Kilowatt-hours and megawatt-hours are mixed: max_energy_mwh gives MWh."
                } else if close(got, 10_000.0 / want) {
                    " Yours is upside down: what was made stands on top."
                } else if close(got, 100.0 - want) {
                    " Yours is the part that was not made."
                } else if got == want.round() {
                    " Do not round the answer. The program does that when it prints."
                } else {
                    " Divide what was made by the most that was possible, and multiply by 100."
                };
                return Err(differs(&format!("{made} MWh of the 1800 MWh a turbine can make in 720 hours is {want:.2} percent.{hint}"), want, got));
            }
        }
        let got = capacity_factor(300.0, 3000.0, 200.0);
        if !close(got, 50.0) {
            return Err(differs("capacity_factor(300, 3000, 200) should be 50. This turbine is a bigger one: with 3,000 kW it can make 600 MWh \
                                in 200 hours. Use the rated power and the hours that the caller gives.", 50.0, got));
        }
        Ok("612 MWh of a possible 1,800 is a 34% capacity factor, and a turbine of another size gets its own maximum.".into())
    });
}
