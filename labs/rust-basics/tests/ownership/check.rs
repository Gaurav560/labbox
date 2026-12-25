use ch06_ownership::*;

#[test]
fn labbox_checks() {
    task("fix_moved_value", || {
        let (mut working, backup) = with_backup(vec![2100.0, 2250.0]);
        working.push(1.0);
        let want = (vec![2100.0, 2250.0, 1.0], vec![2100.0, 2250.0]);
        if (&working, &backup) != (&want.0, &want.1) {
            return Err(differs("with_backup should give the same log twice. The check then added a reading of 1.0 to the \
                                first one; the second must stay as it was.", want, (working, backup)));
        }
        Ok("It compiles, and there are two vectors now: each one has its own owner and its own data.".into())
    });
    task("add_reading", || {
        trying("add_reading(vec![2100.0], 2400.0)");
        let got = add_reading(vec![2100.0], 2400.0);
        if got != vec![2100.0, 2400.0] {
            return Err(differs("add_reading(vec![2100.0], 2400.0) should give the log back with the new reading at its end.", vec![2100.0, 2400.0], got));
        }
        trying("add_reading(vec![], 5.0)");
        let got = add_reading(Vec::new(), 5.0);
        if got != vec![5.0] {
            return Err(differs("An empty log gets its first reading.", vec![5.0], got));
        }
        trying("add_reading(vec![2400.0, 5.5], 2100.0)");
        let got = add_reading(vec![2400.0, 5.5], 2100.0);
        if got != vec![2400.0, 5.5, 2100.0] {
            return Err(differs("the old readings stay in their order, and the new one comes last, also when it is not the largest.",
                               vec![2400.0, 5.5, 2100.0], got));
        }
        Ok("The log moved in, changed, and moved back out: ownership passed both ways.".into())
    });
}
