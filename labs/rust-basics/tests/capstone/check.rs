use axum::body::Body;
use axum::http::{Request, StatusCode};
use axum::Router;
use ch28_capstone::*;
use http_body_util::BodyExt;
use std::sync::mpsc::{self, RecvTimeoutError};
use std::time::Duration;
use tower::ServiceExt;

/// Sends one request to the service, without a network, and gives back the status and the body. It runs on a thread of
/// its own, so that a handler that waits for itself is noticed after 5 seconds.
fn send(app: &Router, request: Request<Body>) -> Result<(StatusCode, String), Fail> {
    let app = app.clone();
    let what = format!("{} {}", request.method(), request.uri());
    trying(what.clone());
    let (answer, answers) = mpsc::channel();
    let handle = std::thread::spawn(move || {
        let runtime = tokio::runtime::Runtime::new().unwrap();
        let got = runtime.block_on(async {
            let response = app.oneshot(request).await.unwrap();
            let status = response.status();
            let bytes = response.into_body().collect().await.unwrap().to_bytes();
            (status, String::from_utf8_lossy(&bytes).into_owned())
        });
        let _ = answer.send(got);
    });
    match answers.recv_timeout(Duration::from_secs(5)) {
        Ok(got) => Ok(got),
        Err(RecvTimeoutError::Timeout) => Err(fail(&format!(
            "{what} got no answer within 5 seconds. Does the handler lock the store a second time while it still holds the first \
             lock? Then it waits for itself. Lock once, keep the guard in a variable, and use that."
        ))),
        Err(RecvTimeoutError::Disconnected) => std::panic::resume_unwind(handle.join().unwrap_err()),
    }
}

fn post(app: &Router, turbine: &str, wind_ms: f64, power_kw: f64) -> Result<StatusCode, Fail> {
    let json = serde_json::json!({"turbine": turbine, "wind_ms": wind_ms, "power_kw": power_kw}).to_string();
    let request = Request::post("/readings").header("content-type", "application/json").body(Body::from(json)).unwrap();
    Ok(send(app, request)?.0)
}

fn get_summary(app: &Router, id: &str) -> Result<(StatusCode, String), Fail> {
    send(app, Request::get(format!("/turbines/{id}/summary")).body(Body::empty()).unwrap())
}

#[test]
fn labbox_checks() {
    task("post_reading", || {
        let store = Store::default();
        let app = app(store.clone());
        let cases = [
            ("T12", 7.5, 140.0, 201, "This is a good reading."),
            ("T12", 8.1, 9999.0, 422, "No turbine of this farm can make more than 2,500 kW."),
            ("T12", 8.1, -50.0, 422, "This service counts only power that a turbine makes, from 0 up."),
            ("T12", 13.0, 2500.0, 201, "Exactly 2,500 kW is full power, and that is a good reading."),
            ("T12", 2.0, 0.0, 201, "A turbine that stands still makes 0 kW, and that is a good reading, too."),
            ("T07", 12.4, 2100.0, 201, "This is a good reading, from another turbine."),
            ("T12", 13.0, 2500.5, 422, "That is more than 2,500 kW, by a small fraction."),
            ("T12", 2.0, -0.5, 422, "That is below 0, by a small fraction."),
            ("T31", 9.0, 9999.0, 422, "No turbine of this farm can make more than 2,500 kW."),
        ];
        for (turbine, wind_ms, power_kw, want, why) in cases {
            let got = post(&app, turbine, wind_ms, power_kw)?;
            if got == StatusCode::NOT_IMPLEMENTED {
                return Err(fail("add_reading still answers 501 Not Implemented. Write your code in place of the two lines below the TODO."));
            }
            if got.as_u16() != want {
                let want = StatusCode::from_u16(want).unwrap();
                return Err(differs(&format!("POST /readings for {turbine} with {power_kw} kW. {why}"), format_args!("{want}"), format_args!("{got}")));
            }
        }
        let store = store.lock().unwrap();
        let kept = |id: &str| -> Vec<f64> { store.get(id).map(|list| list.iter().map(|r| r.power_kw).collect()).unwrap_or_default() };
        let (t12, t07) = (kept("T12"), kept("T07"));
        if t12 == [0.0] {
            return Err(differs(
                "T12 sent three good readings, and only the last one is still in the store. A new reading joins the turbine's list. It must \
                 not replace it. The powers kept for T12:",
                [140.0, 2500.0, 0.0],
                t12,
            ));
        }
        if t12 != [140.0, 2500.0, 0.0] {
            let msg = if t12.contains(&9999.0) || t12.contains(&-50.0) {
                "A reading that is refused must not be stored. The powers kept for T12:"
            } else if t12.len() == 3 && t12.contains(&140.0) && t12.contains(&2500.0) {
                "All three good readings of T12 are kept, but not in the order in which they came. A new one goes to the end of the list. The powers kept \
                 for T12:"
            } else {
                "T12 sent three good readings, and each of them belongs in the list under \"T12\". The powers kept there:"
            };
            return Err(differs(msg, [140.0, 2500.0, 0.0], t12));
        }
        if t07 != [2100.0] {
            return Err(differs("T07 sent one good reading. The powers kept under \"T07\":", [2100.0], t07));
        }
        if store.contains_key("T31") {
            return Err(fail("T31 sent one reading, and it was refused. But now the store has an empty list for T31, and the summary of an empty list is \
                nonsense. Refuse first, and ask for the turbine's entry after that."));
        }
        Ok("Every good reading is kept under its turbine, and the other ones were refused with 422.".into())
    });
    task("summary_route", || {
        let store = Store::default();
        for (turbine, wind_ms, power_kw) in [
            ("T12", 7.5, 140.0), // weak: the curve expects 312.5 kW, and 80% of that is 250
            ("T12", 7.5, 300.0), // less than expected, but more than 80% of it
            ("T12", 7.9, 330.0), // the same: 80% of 403.4 is 322.8
            ("T12", 2.0, 0.0),   // too little wind: 0 kW expected
            ("T12", 10.0, 0.0),  // weak: it stands still in a good wind
            ("T07", 12.4, 2100.0),
            ("T07", 12.6, 2105.0),
        ] {
            let reading = Reading { turbine: turbine.into(), wind_ms, power_kw };
            store.lock().unwrap().entry(turbine.to_string()).or_default().push(reading);
        }
        let app = app(store);
        for (id, readings, average, weak) in [("T12", 5, 154.0, 2), ("T07", 2, 2102.5, 0)] {
            let (status, body) = get_summary(&app, id)?;
            if status == StatusCode::NOT_IMPLEMENTED {
                return Err(fail("summary still answers 501 Not Implemented. Write your code in place of the two lines below the TODO."));
            }
            if status != StatusCode::OK {
                return Err(differs(&format!("{id} has sent {readings} readings. The status of GET /turbines/{id}/summary:"), format_args!("200 OK"), format_args!("{status}")));
            }
            let json: serde_json::Value = serde_json::from_str(&body).unwrap_or_default();
            let number = |field: &str| json[field].as_f64().unwrap_or(-1.0);
            let want = format!("{{\"turbine\":\"{id}\",\"readings\":{readings},\"average_kw\":{average:?},\"underperforming\":{weak}}}");
            if json["turbine"] != id || number("readings") != readings as f64 {
                return Err(differs(&format!("The summary has to be about {id} alone, and count its {readings} readings."), format_args!("{want}"), format_args!("{body}")));
            }
            if !close(number("average_kw"), average) {
                return Err(differs(&format!("The average power of {id}'s {readings} readings, in kW, is {average}."), format_args!("{want}"), format_args!("{body}")));
            }
            if number("underperforming") != weak as f64 {
                let msg = if id == "T12" {
                    "Two of T12's five readings are weak. 140 kW at 7.5 m/s is one: the curve expects 312.5 kW, and 80% of that is 250. The other is \
                     0 kW at 10 m/s, where 1,176 kW are expected. The 300 kW at 7.5 m/s and the 330 kW at 7.9 m/s are above their 80%. At 2 m/s \
                     the curve expects 0 kW, so 0 kW is not less than that."
                } else {
                    "None of T07's readings is weak: it made 2,100 and 2,105 kW where the curve expects 2,500, and 80% of that is 2,000."
                };
                return Err(differs(msg, format_args!("{want}"), format_args!("{body}")));
            }
        }
        let (status, _) = get_summary(&app, "T99")?;
        if status != StatusCode::NOT_FOUND {
            return Err(differs("T99 has never sent a reading. The status of GET /turbines/T99/summary:", format_args!("404 Not Found"), format_args!("{status}")));
        }
        Ok("The control room's question is answered as JSON, and a turbine nobody has heard from is a 404.".into())
    });
}
