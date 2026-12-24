use ch13_vec_and_string::*;

#[test]
fn labbox_checks() {
    task("moving_average", || {
        let want = [15.0, 25.0, 35.0];
        trying("moving_average(&[10.0, 20.0, 30.0, 40.0], 2)");
        let got = moving_average(&[10.0, 20.0, 30.0, 40.0], 2);
        if got.len() != 3 || got.iter().zip(want).any(|(a, b)| !close(*a, b)) {
            return Err(differs("10, 20, 30, 40 with a window of 2: the runs are 10 and 20, then 20 and 30, then 30 and 40.", want, got));
        }
        trying("moving_average(&[2100.0, 2180.0, 2490.0], 3)");
        let got = moving_average(&[2100.0, 2180.0, 2490.0], 3);
        if got.len() != 1 || !close(got[0], 2256.667) {
            return Err(differs("Three readings with a window of 3 are one run, so there is one average.", "[2256.67]", got));
        }
        trying("moving_average(&[1850.0], 3)");
        let got = moving_average(&[1850.0], 3);
        if !got.is_empty() {
            return Err(differs("One reading is too short for a window of 3, so there is no average.", "[]", got));
        }
        Ok("A sliding window over the log, each average pushed onto a new Vec.".into())
    });
    task("as_sentence", || {
        let cases: [(&[&str], &str, &str); 5] = [
            (&[], "no turbines", "this arm was there already"), (&["T07"], "T07", "this arm was there already"),
            (&["T07", "T12"], "T07 and T12", "two ids have no comma"),
            (&["T07", "T12", "T31"], "T07, T12 and T31", "one comma, and no comma before the \"and\""),
            (&["T07", "T12", "T31", "T40"], "T07, T12, T31 and T40", "a comma between the ids, and none before the first")];
        for (ids, want, why) in cases {
            trying(format!("as_sentence({ids:?})"));
            let got = as_sentence(ids);
            if got != want {
                return Err(differs(&format!("as_sentence({ids:?}) is another text: {why}."), want, got));
            }
        }
        Ok("Commas between, \"and\" before the last: a String built piece by piece.".into())
    });
}
