use ch13_vec_and_string::*;

#[test]
fn labbox_checks() {
    task("moving_average", || {
        let want = [15.0, 25.0, 35.0];
        trying("moving_average(&[10.0, 20.0, 30.0, 40.0], 2)");
        let got = moving_average(&[10.0, 20.0, 30.0, 40.0], 2);
        let is = |other: &[f64]| got.len() == other.len() && got.iter().zip(other).all(|(a, b)| close(*a, *b));
        if !is(&want) {
            let why = if is(&[15.0, 40.0, 75.0]) {
                " The first average is right, and the later ones grow: each run needs a sum of its own, which begins at zero."
            } else if is(&[30.0, 50.0, 70.0]) {
                " These are the sums. An average is the sum divided by the number of readings in the run."
            } else if is(&[7.5, 12.5, 17.5]) {
                " Divide by the number of readings in one run, which is `window`, and not by the length of the whole log."
            } else if is(&[15.0, 35.0]) {
                " The runs overlap: the next one begins only one reading later. `chunks` cuts the log into pieces, `windows` slides along it."
            } else if is(&[15.0, 25.0]) {
                " The last run is missing."
            } else if is(&[10.0, 15.0, 25.0, 35.0]) || is(&[15.0, 25.0, 35.0, 40.0]) {
                " That is one too many: a run that is not full does not count."
            } else if is(&[15.0]) {
                " Only the first run is in it. Does the function give its answer back inside the loop?"
            } else if got.is_empty() {
                " An empty vector came back. println! only shows a value. The averages have to be in the vector that the function gives back."
            } else {
                ""
            };
            return Err(differs(&format!("10, 20, 30, 40 with a window of 2: the runs are 10 and 20, then 20 and 30, then 30 and 40.{why}"), want, &got));
        }
        trying("moving_average(&[2100.0, 2180.0, 2490.0], 3)");
        let got = moving_average(&[2100.0, 2180.0, 2490.0], 3);
        if got.len() != 1 {
            return Err(differs("Three readings with a window of 3 are one run, so there is one average.", [2256.6666666666665], got));
        }
        if !close(got[0], 2256.667) {
            let why = if (got[0] - 2256.667).abs() < 1.0 { " Do not round it." } else { "" };
            return Err(differs(&format!("the average of 2100, 2180 and 2490 (a window of 3) comes out differently.{why}"), [2256.6666666666665], got));
        }
        trying("moving_average(&[1850.0], 3)");
        let got = moving_average(&[1850.0], 3);
        if !got.is_empty() {
            return Err(differs("One reading is too short for a window of 3, so there is no average.", Vec::<f64>::new(), got));
        }
        trying("moving_average(&[5.0, 7.0], 1)");
        let got = moving_average(&[5.0, 7.0], 1);
        if got.len() != 2 || !close(got[0], 5.0) || !close(got[1], 7.0) {
            return Err(differs("with a window of 1, every reading is its own average.", [5.0, 7.0], got));
        }
        Ok("One average for every run of readings, and none for a log that is too short.".into())
    });
    task("as_sentence", || {
        let cases: [(&[&str], &str, &str); 5] = [
            (&[], "no turbines", "this arm was there already"), (&["T07"], "T07", "this arm was there already"),
            (&["T07", "T12"], "T07 and T12", "two ids have no comma"),
            (&["T07", "T12", "T31"], "T07, T12 and T31", "one comma with a space after it, and no comma before the \"and\""),
            (&["T07", "T12", "T31", "T40"], "T07, T12, T31 and T40", "a comma and a space between the ids, and none before the first")];
        for (ids, want, why) in cases {
            trying(format!("as_sentence({ids:?})"));
            let got = as_sentence(ids);
            if got != want {
                let last = ids.last().copied().unwrap_or("");
                let why = if ids.len() < 2 {
                    why
                } else if got.contains('[') || got.contains('{') {
                    "the ids stand in it as plain text, without brackets"
                } else if got.starts_with(',') {
                    "a comma goes between two ids, so the first one has none in front"
                } else if got.contains(", and") || got.contains(",  and") {
                    "there is no comma before the \"and\""
                } else if !got.contains(" and ") {
                    "before the last id stands the word \"and\", with a space on each side"
                } else if got.matches(" and ").count() > 1 {
                    "\"and\" stands only before the last id. Between the others there is a comma"
                } else if !got.ends_with(last) {
                    "the last id is missing at the end"
                } else if got.matches(last).count() > 1 {
                    "the last id is in it twice. The commas are for the ids in `rest`"
                } else if ids.iter().any(|id| !got.contains(id)) {
                    "an id is missing"
                } else {
                    why
                };
                return Err(differs(&format!("as_sentence({ids:?}) is another text: {why}."), want, got));
            }
        }
        Ok("Commas between the ids, \"and\" before the last one.".into())
    });
}
