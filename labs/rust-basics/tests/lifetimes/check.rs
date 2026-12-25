use ch19_lifetimes::*;

/// What stronger may give back: a reference, or (too much work) a copy.
trait Answer {
    const COPY: bool;
    fn turbine(&self) -> String;
}
impl Answer for &Reading {
    const COPY: bool = false;
    fn turbine(&self) -> String {
        self.turbine.clone()
    }
}
impl Answer for Reading {
    const COPY: bool = true;
    fn turbine(&self) -> String {
        self.turbine.clone()
    }
}
fn look<A: Answer>(answer: A) -> (String, bool) {
    (answer.turbine(), A::COPY)
}

#[test]
fn labbox_checks() {
    task("stronger", || {
        let a = Reading::new("T07", 12.4, 2100.0);
        let b = Reading::new("T12", 7.5, 140.0);
        let c = Reading::new("T19", 14.0, 2500.0);
        let (same, stormy) = (Reading::new("T31", 12.5, 2100.0), Reading::new("T40", 23.0, 900.0));
        for (first, second, want, why) in [(&a, &b, "T07", "2100 kW is more than 140 kW"), (&a, &c, "T19", "2500 kW is more than 2100 kW"),
                                           (&a, &stormy, "T07", "2100 kW is more than 900 kW; the power decides, and not the wind"),
                                           (&a, &same, "T07", "both make 2100 kW, and on a tie the first one wins")] {
            let (got, copied) = look(stronger(first, second));
            if copied {
                return Err(fail("stronger returns a copy of a reading. It should return a reference to one of its inputs, so nothing is copied."));
            }
            if got != want {
                return Err(differs(&format!("stronger of {} and {}: {why}.", first.turbine, second.turbine), want, got));
            }
        }
        Ok("The signature now says: the answer may be used as long as both inputs are there. It compiles.".into())
    });
    task("zero_copy", || {
        let line = String::from("T07,2026-11-24 10:10,12.4,2100");
        let want = LogLine { turbine: "T07", time: "2026-11-24 10:10", wind: "12.4", power: "2100" };
        let Some(got) = LogLine::parse(&line) else {
            return Err(differs("This line has four fields, and your function gives None. Which of your conditions says no to it? (With next(): \
                                after the fourth piece nothing is left, so a fifth next() says None, and there `?` would end the function.)", Some(&want), None::<LogLine>));
        };
        if got != want {
            return Err(differs("The four fields should come in the order of the line: turbine, time, wind, power.", &want, &got));
        }
        if got.turbine.as_ptr() != line.as_ptr() {
            return Err(fail("The turbine does not point into the line. Do not copy the fields: use the pieces of the line as they are."));
        }
        let odd = "T07,2026-11-24 10:50,windy,22O0";
        trying(format!("LogLine::parse({odd:?})"));
        let (want, got) = (Some(LogLine { turbine: "T07", time: "2026-11-24 10:50", wind: "windy", power: "22O0" }), LogLine::parse(odd));
        if got != want {
            return Err(differs(&format!("LogLine::parse({odd:?}) should be Some(...): the line has four fields. They stay texts here, so it does \
                                         not matter yet what stands in them."), want, got));
        }
        for (bad, why) in [("T07,2026-11-24 10:20,12.9", "it has three fields"), ("a,b,c,d,e", "it has five fields"), ("broken line", "it has one field")] {
            trying(format!("LogLine::parse({bad:?})"));
            if let Some(got) = LogLine::parse(bad) {
                return Err(differs(&format!("LogLine::parse({bad:?}) should be None: {why}."), None::<LogLine>, Some(got)));
            }
        }
        Ok("Four views into one line: no String was made for any field.".into())
    });
}
