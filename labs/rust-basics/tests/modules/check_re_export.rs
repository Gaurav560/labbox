use ch12_modules::farm_summary;

#[test]
fn labbox_checks() {
    task("re_export", || {
        let got = farm_summary(&["T31,a,25.6,0"]);
        if got.readings != 1 || got.turbines != 1 {
            return Err(fail("farm_summary is reachable, but did not summarise one line correctly."));
        }
        // The name of a function says where it was written. Behind a re-export it is still report::farm_summary.
        if !std::any::type_name_of_val(&farm_summary).contains("::report::") {
            return Ok("ch12_modules::farm_summary works. Yours is a second function that calls the first one. `pub use` gives the same function a second path, in a single line.".into());
        }
        Ok("pub use made ch12_modules::farm_summary a short path to the same function.".into())
    });
}
