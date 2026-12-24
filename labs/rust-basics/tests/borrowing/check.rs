use ch07_borrowing::*;

#[test]
fn labbox_checks() {
    task("average_power", || {
        let log = vec![2100.0, 2250.0, 1950.0];
        let got = average_power(&log);
        if !close(got, 2100.0) {
            let hint = if close(got, 6300.0) {
                " Yours is the sum: divide it by the number of readings."
            } else if close(got, 700.0) {
                " Yours is the first reading divided by three. Is there a `return` inside the loop? It ends the whole function."
            } else {
                ""
            };
            return Err(differs(&format!("the average of 2100, 2250 and 1950 kW is 2100.{hint}"), 2100.0, got));
        }
        let got = average_power(&vec![1000.0, 2000.0]);
        if !close(got, 1500.0) {
            return Err(differs("the average of 1000 and 2000 kW is 1500. This log has two readings: divide by the length of the log you get.", 1500.0, got));
        }
        trying("average_power(&Vec::new())");
        let got = average_power(&Vec::new());
        if got != 0.0 {
            return Err(differs("an empty log should give 0.0. Look at that case before you divide: 0.0 / 0.0 is NaN, \"not a number\".", 0.0, got));
        }
        Ok("The function read the log through a reference; the caller still owns it.".into())
    });
    task("cap_readings", || {
        let mut log = vec![2100.0, 9999.0, 2500.0, 3100.5];
        cap_readings(&mut log, 2500.0);
        if log != vec![2100.0, 2500.0, 2500.0, 2500.0] {
            let hint = if log == vec![2100.0, 9999.0, 2500.0, 3100.5] {
                " The log is still what it was before the call. If your loop changed something, it was a copy: of the log, or of one number."
            } else {
                ""
            };
            return Err(differs(&format!("after cap_readings(&mut log, 2500.0), every reading above 2500 in the caller's log should \
                                         be 2500, and the others should be as they were.{hint}"), vec![2100.0, 2500.0, 2500.0, 2500.0], log));
        }
        let mut log = vec![1500.0, 2100.0];
        cap_readings(&mut log, 2000.0);
        if log != vec![1500.0, 2000.0] {
            return Err(differs("after cap_readings(&mut log, 2000.0), nothing in the log should be above 2000: the limit is the one \
                                that the caller gives.", vec![1500.0, 2000.0], log));
        }
        Ok("A mutable borrow changed the caller's vector in place, without moving it.".into())
    });
}
