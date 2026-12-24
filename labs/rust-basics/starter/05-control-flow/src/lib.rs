//! Chapter 5: if, loop, while and for.

/// What a turbine does at a wind speed: below 3 m/s it waits, from 25 m/s it stops to protect itself.
pub fn status(wind_ms: f64) -> &'static str {
    // TODO (task status): give back one of three texts: too calm, generating, or storm stop. Mind the two edges:
    //   exactly 3 m/s and exactly 25 m/s.
    todo!("the status at {wind_ms} m/s")
}

/// How many of a day's 24 hourly wind speeds were good for generating.
pub fn hours_generating(winds: [f64; 24]) -> u32 {
    // TODO (task hours_generating): go through the hours one by one, ask `status` about each, and count the good ones.
    todo!("the generating hours of a day that starts with {} m/s", winds[0])
}

/// The first hour (0 to 23) with a storm stop, if there was one.
pub fn first_storm_hour(winds: [f64; 24]) -> Option<usize> {
    let mut hour = 0;
    while hour < winds.len() {
        if status(winds[hour]) == "storm stop" {
            return Some(hour);
        }
        hour += 1;
    }
    None
}
