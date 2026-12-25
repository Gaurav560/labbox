use ch16_error_types::*;

#[test]
fn labbox_checks() {
    task("load_with_context", || {
        let dir = std::env::temp_dir();
        let good = dir.join("labbox_good.log");
        let bad = dir.join("labbox_bad.log");
        std::fs::write(&good, "T07,a,12.4,2100\nT07,b,12.9,2180\n").unwrap();
        std::fs::write(&bad, "T12,a,7.5,140\nT12,b,7.9\nT12,c,8.0,170\n").unwrap();
        let got = load(good.to_str().unwrap()).map_err(|e| {
            let text = format!("{e:#}");
            let why = if text.contains("line 3") {
                ". The file ends with a line break, and behind it there is no third line. `lines()` knows that, `split('\\n')` does not."
            } else {
                ""
            };
            format!("a good file with two lines gives an error: {text}{why}")
        })?;
        let powers: Vec<f64> = got.iter().map(|r| r.power_kw).collect();
        if powers != [2100.0, 2180.0] {
            return Err(differs("A good file with two lines gives both readings, in the order of the file. These are their powers.", [2100.0, 2180.0], powers));
        }
        let want = "...labbox_bad.log, line 2: expected 4 fields, found 3";
        trying("load for a file with a broken second line");
        match load(bad.to_str().unwrap()) {
            Ok(got) => return Err(differs("Line 2 of the file is cut short, so load must stop with an error. It returned readings.", want, got)),
            Err(e) => {
                let text = format!("{e:#}");
                for (part, why) in [("expected 4 fields, found 3", "the cause, which parse_reading gave"), ("line 2", "the number of the line, counted from 1"),
                                    ("labbox_bad.log", "the file"), ("labbox_bad.log, line 2", "the file, a comma, a space, and the line, as in the task")] {
                    if !text.contains(part) {
                        return Err(differs(&format!("Line 2 of the file is cut short. The error does not say {part:?}: {why}."), want, text));
                    }
                }
            }
        }
        let want = "cannot read /nowhere/t99.log: No such file or directory (os error 2)";
        trying("load(\"/nowhere/t99.log\"), a file that does not exist");
        match load("/nowhere/t99.log") {
            Ok(got) => return Err(differs("A missing file must be an error. load returned readings.", want, got)),
            Err(e) => {
                let text = format!("{e:#}");
                for (part, why) in [("cannot read /nowhere/t99.log", "the context, with the words of the task"), ("No such file", "the cause, which the operating system gave")] {
                    if !text.contains(part) {
                        return Err(differs(&format!("The file is missing. The error does not say {part:?}: {why}."), want, text));
                    }
                }
            }
        }
        Ok("Errors that say where (file, line) and why (the cause underneath).".into())
    });
}
