use ch12_modules::farm_summary;

#[test]
fn labbox_checks() {
    task("re_export", || {
        let got = farm_summary(&["T31,a,25.6,0"]);
        if got.readings != 1 || got.turbines != 1 {
            return Err(fail("farm_summary is reachable, but did not summarise one line correctly."));
        }
        let lib = source("lib.rs");
        if !defines(&source("report.rs"), "fn farm_summary") {
            return Err(fail("the short path works. But the function has left report.rs, so the long path is gone, and other programs use it. \
                The function stays in report.rs. lib.rs only gets one line, which gives it a second path."));
        }
        let own = lib.split("fn farm_summary").nth(1).unwrap_or("").split("\n}").next().unwrap_or("");
        if own.contains("parse_line") {
            return Err(fail("the short path works, but there are two functions `farm_summary` now, one in lib.rs and one in report.rs. When one \
                of them is repaired, the other one keeps the mistake. Take the one in lib.rs away, and give the one in report.rs a second path."));
        }
        if defines(&lib, "fn farm_summary") {
            return Ok("ch12_modules::farm_summary works. Yours is a second function that calls the first one. `pub use` gives the same function a second path, in a single line.".into());
        }
        Ok("pub use made ch12_modules::farm_summary a short path to the same function.".into())
    });
}
