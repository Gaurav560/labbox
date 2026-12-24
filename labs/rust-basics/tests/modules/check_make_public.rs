use ch12_modules::reading::{parse_line, Reading};
use ch12_modules::report::{farm_summary, Summary};

/// A file of the learner's library, without its comments. Empty when there is no such file.
fn code(file: &str) -> String {
    let mut text = std::fs::read_to_string(format!("{}/src/{file}", env!("CARGO_MANIFEST_DIR"))).unwrap_or_default();
    while let Some(a) = text.find("/*") {
        let b = text[a..].find("*/").map_or(text.len(), |n| a + n + 2);
        text.replace_range(a..b, "");
    }
    text.lines().filter(|line| !line.trim_start().starts_with("//")).collect::<Vec<_>>().join("\n")
}

#[test]
fn labbox_checks() {
    task("make_public", || {
        trying("parse_line(\"T07,2026-11-24 10:10,12.4,2100\")");
        let got = parse_line("T07,2026-11-24 10:10,12.4,2100");
        let want = Reading { turbine: "T07".into(), time: "2026-11-24 10:10".into(), wind_ms: 12.4, power_kw: 2100.0 };
        if got.as_ref() != Some(&want) {
            return Err(differs("parse_line gives another answer than before for \"T07,2026-11-24 10:10,12.4,2100\". Its code only moves, it does not change.", Some(&want), got));
        }
        if let Some(r) = parse_line("T12,b,windy,0") {
            return Err(differs("parse_line gave a Reading for the broken line \"T12,b,windy,0\". Its code only moves, it does not change.", "None", Some(r)));
        }
        let got = farm_summary(&["T07,a,12.4,2100", "T07,b,12.9,2180", "T12,a,3.1,60", "T12,b,windy,0"]);
        if got.turbines != 2 || got.readings != 3 || got.skipped != 1 || !close(got.energy_mwh, 0.7233) {
            return Err(differs("farm_summary should count 2 turbines, 3 readings and 1 skipped line.",
                               Summary { turbines: 2, readings: 3, skipped: 1, energy_mwh: 0.7233 }, got));
        }
        let (file, lib) = (code("reading.rs") + &code("reading/mod.rs"), code("lib.rs"));
        for name in ["struct Reading", "fn parse_line"] {
            if !file.contains(name) {
                return Err(fail(&format!("the module `reading` works, but `{name}` does not stand in src/reading.rs. Give the module a file of its own: \
                    the code goes there, and lib.rs only names the module, with a semicolon and no curly brackets.")));
            }
            if lib.contains(name) {
                return Err(fail(&format!("src/reading.rs is right. But `{name}` still stands in lib.rs, too, so there are two of them. Remove the old one.")));
            }
        }
        Ok("The readings have a file of their own, and `pub` opens what other programs need.".into())
    });
}
