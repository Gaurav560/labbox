use ch26_async::*;
use std::time::{Duration, Instant};

/// What poll answers for this turbine.
fn answer(id: &str) -> (String, f64) {
    (id.to_string(), 1_800.0 + (delay_ms(id) % 7) as f64 * 100.0)
}

#[test]
fn labbox_checks() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    task("concurrent_poll", || {
        // T20 first and T01 last: only a sort puts them in order.
        let ids: Vec<String> = (1..=20).rev().map(|n| format!("T{n:02}")).collect();
        let ids: Vec<&str> = ids.iter().map(|s| s.as_str()).collect();
        let want: Vec<(String, f64)> = ids.iter().rev().map(|id| answer(id)).collect();
        let start = Instant::now();
        let got = rt.block_on(poll_all(&ids));
        let took = start.elapsed();
        if got.len() != 20 {
            return Err(differs("20 turbines were asked. How many answers came back?", 20, got.len()));
        }
        if took > Duration::from_millis(1000) {
            return Err(differs("The answers are there, but the waits of the turbines added up. When all of them wait at the same time, \
                20 turbines take about 0.15 s.", "under 1 s", format!("{:.2} s", took.as_secs_f64())));
        }
        if got != want {
            let mut sorted = got.clone();
            sorted.sort_by(|a, b| a.0.cmp(&b.0));
            if sorted == want {
                return Err(differs("All 20 answered in time, but they are not sorted by id. The first three ids:", ["T01", "T02", "T03"], got.iter().take(3).map(|a| a.0.as_str()).collect::<Vec<_>>()));
            }
            let wrong = (0..20).find(|&i| sorted[i] != want[i]).unwrap_or(0);
            return Err(differs("Each turbine should come back once, with its own answer from poll. The first wrong one, sorted by id:", &want[wrong], &sorted[wrong]));
        }
        Ok(format!("20 radios answered in {:.2} s, all waiting at the same time.", took.as_secs_f64()))
    });
    task("with_timeout", || {
        let ask = |id: &str, ms: u64| {
            trying(format!("poll_with_timeout({id:?}, {ms} ms)"));
            let start = Instant::now();
            (rt.block_on(poll_with_timeout(id, Duration::from_millis(ms))), start.elapsed())
        };
        let (slow, took) = ask("T31", 300);
        if slow != Err("T31 did not answer in 300 ms".to_string()) {
            let why = match &slow {
                Ok(_) => "T31 needs 3 seconds, and the limit is 300 ms.",
                Err(text) if text.starts_with("T31 did not answer in") => "T31 is given up on, and its text is almost right. It ends with the limit in milliseconds: `300 ms`.",
                Err(_) => "T31 is given up on, but the text says something else than the one of the task.",
            };
            return Err(differs(why, "Err(\"T31 did not answer in 300 ms\")", format!("{slow:?} after {:.1} s", took.as_secs_f64())));
        }
        if took > Duration::from_millis(1500) {
            return Err(differs("The error for T31 is right, but it came only after the full wait. Give up as soon as the limit is over.", "after about 0.3 s", format!("after {:.1} s", took.as_secs_f64())));
        }
        let (quick, mut took) = ask("T07", 2_000);
        if quick != Ok(answer("T07")) {
            return Err(differs("T07 answers in time (a limit of 2000 ms), so its answer comes back in Ok.", Ok::<_, String>(answer("T07")), quick));
        }
        // T07 needs 0.14 s. A machine that stands still for a moment does that once, and not five times in a row.
        for _ in 0..4 {
            if took > Duration::from_millis(230) {
                took = took.min(ask("T07", 2_000).1);
            }
        }
        if took > Duration::from_millis(230) {
            return Err(differs("T07's answer is right, but it takes twice the time that its radio link needs. Is the turbine asked once more after the \
                                timeout? Its answer is in the `Ok` of the timeout already.", "after about 0.14 s", format!("after {:.2} s", took.as_secs_f64())));
        }
        // Three tries: on a machine that stands still for a moment, the answer and the limit can come at the same time.
        let tries = [(); 3].map(|_| ask("T07", 20).0);
        let tight = tries.iter().find(|answer| answer.is_err()).unwrap_or(&tries[0]);
        if tight != &Err("T07 did not answer in 20 ms".to_string()) {
            return Err(differs("The limit counts for every turbine: T07 needs more than 100 ms, so a limit of 20 ms is too short.", "Err(\"T07 did not answer in 20 ms\")", tight));
        }
        Ok("The slow radio was given up on after 0.3 s, and the program moved on.".into())
    });
}
