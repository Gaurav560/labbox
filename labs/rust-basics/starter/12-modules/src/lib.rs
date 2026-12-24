//! Chapter 12: the Windwatch library. Each `mod` line below is a file in src/.
pub mod report; // src/report.rs: the farm's summary

// TODO (task re_export): give farm_summary a second, shorter path. Users should be able to write
//   ch12_modules::farm_summary instead of ch12_modules::report::farm_summary.

/// One line of text for the control room's screen.
pub fn summary_text(lines: &[&str]) -> String {
    let s = report::farm_summary(lines);
    format!("{} turbines, {} readings ({} skipped), {:.2} MWh", s.turbines, s.readings, s.skipped, s.energy_mwh)
}

// TODO (task make_public): everything below belongs in a module of its own, `reading`, in the file src/reading.rs. Programs
//   outside this library use `Reading`, its fields and `parse_line` from there.

/// One line of a turbine's log, as one value with named fields.
#[derive(Debug, Clone, PartialEq)]
struct Reading {
    turbine: String,
    time: String,
    wind_ms: f64,
    power_kw: f64,
}

/// A log line as a Reading, or None if it is broken (chapter 11).
fn parse_line(line: &str) -> Option<Reading> {
    let parts: Vec<&str> = line.split(',').collect();
    let [turbine, time, wind, power] = parts[..] else {
        return None;
    };
    let Ok(wind_ms) = wind.trim().parse::<f64>() else {
        return None;
    };
    let Ok(power_kw) = power.trim().parse::<f64>() else {
        return None;
    };
    Some(Reading { turbine: turbine.to_string(), time: time.to_string(), wind_ms, power_kw })
}
