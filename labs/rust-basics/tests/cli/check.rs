use ch23_cli::*;
use clap::Parser;

#[test]
fn labbox_checks() {
    task("cli_args", || {
        let ask = |line: &str| {
            Args::try_parse_from(line.split(' '))
                .map_err(|e| {
                    let text = e.to_string(); // its first paragraph says what is wrong, the rest how to use the program
                    let reason: Vec<&str> = text.split("\n\n").next().unwrap_or("").split_whitespace().collect();
                    format!("clap refused  {line}  with: {}.", reason.join(" "))
                })
        };
        let shown = |args: &Args| format!("turbine {:?}, low_kw {}", args.turbine, args.low_kw);
        let both = ask("windwatch farm.csv --turbine T07 --low-kw 150")?;
        if both.turbine.as_deref() != Some("T07") || both.low_kw != 150.0 {
            return Err(differs("windwatch farm.csv --turbine T07 --low-kw 150  should fill both fields.", "turbine Some(\"T07\"), low_kw 150", shown(&both)));
        }
        let plain = ask("windwatch farm.csv").map_err(|e| format!("{e} Both options may be left out."))?;
        if plain.turbine.is_some() || plain.low_kw != 200.0 {
            return Err(differs("windwatch farm.csv  has no options, so there is no turbine and the limit is the default, 200.", "turbine None, low_kw 200", shown(&plain)));
        }
        if ask("windwatch farm.csv T07").is_ok() {
            return Err(fail("windwatch farm.csv T07  was accepted. T07 without --turbine should be refused: only the file is a position."));
        }
        Ok("Two options with names, one with a default: clap wrote the parsing and the --help.".into())
    });
    task("read_csv", || {
        let dir = std::env::temp_dir();
        let good = dir.join("labbox_farm.csv");
        let bad = dir.join("labbox_broken.csv");
        std::fs::write(&good, "turbine,time,wind_ms,power_kw\nT07,10:10,12.4,2100\nT12,10:10,7.5,140\n").unwrap();
        std::fs::write(&bad, "turbine,time,wind_ms,power_kw\nT07,10:10,12.4,2100\nT07,10:20,12.9,22O0\nT12,10:20,7.9,165\n").unwrap();
        let rows = read_readings(&good).map_err(|e| format!("a good file with two rows gave an error: {e:#}"))?;
        let want = vec![Reading { turbine: "T07".into(), time: "10:10".into(), wind_ms: 12.4, power_kw: 2100.0 },
                        Reading { turbine: "T12".into(), time: "10:10".into(), wind_ms: 7.5, power_kw: 140.0 }];
        if rows != want {
            return Err(differs("A file with two rows should give two Readings, in the order of the file.", &want, &rows));
        }
        let problem = |path: &std::path::Path| match read_readings(path) {
            Ok(rows) => format!("Ok with {} readings", rows.len()),
            Err(e) => format!("{e:#}"),
        };
        let start = format!("bad row in {}", bad.display());
        let got = problem(&bad);
        if !got.starts_with(&start) {
            return Err(differs("The power in the second row is 22O0, no number. The error should start with \"bad row in\" and the file's path.", format!("{start}: ..."), got));
        }
        if !got.contains("invalid float literal") {
            return Err(differs("The error names the file, but csv's own reason is lost. Keep it behind your message, as with_context does.", format!("{start}: CSV deserialize error: ... invalid float literal"), got));
        }
        let got = problem(std::path::Path::new("/nowhere/farm.csv"));
        if !got.starts_with("cannot open /nowhere/farm.csv") {
            return Err(differs("The file is not there. The error should start with \"cannot open\" and the path.", "cannot open /nowhere/farm.csv: ...", got));
        }
        if !got.contains("No such file") {
            return Err(differs("The error names the file, but the reason of the operating system is lost. Keep it behind your message, as with_context does.", "cannot open /nowhere/farm.csv: No such file or directory (os error 2)", got));
        }
        Ok("csv read each row, and serde filled a Reading by the names in the header.".into())
    });
}
