// Chapter 28, a worked example: the web service of the farm's store room.  cargo run --example parts
use std::collections::HashMap;
use std::sync::{Arc, Mutex};

use axum::extract::{Path, State};
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::{Deserialize, Serialize};

#[derive(Deserialize, Serialize)]
struct Part {
    name: String,
    count: u32,
}

/// How many pieces of each part are in the store room.
type Stock = Arc<Mutex<HashMap<String, u32>>>;

/// POST /parts: a delivery. 201 when it is counted, 422 for a delivery of nothing.
async fn deliver(State(stock): State<Stock>, Json(part): Json<Part>) -> StatusCode {
    if part.count == 0 {
        return StatusCode::UNPROCESSABLE_ENTITY;
    }
    let mut stock = stock.lock().unwrap();
    *stock.entry(part.name).or_default() += part.count;
    StatusCode::CREATED
}

/// GET /parts/{name}: how many there are. 404 for a part that was never delivered.
async fn look_up(State(stock): State<Stock>, Path(name): Path<String>) -> Result<Json<Part>, StatusCode> {
    let stock = stock.lock().unwrap();
    let count = stock.get(&name).ok_or(StatusCode::NOT_FOUND)?;
    Ok(Json(Part { name, count: *count }))
}

fn app(stock: Stock) -> Router {
    Router::new()
        .route("/parts", post(deliver))
        .route("/parts/{name}", get(look_up))
        .with_state(stock)
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let listener = tokio::net::TcpListener::bind("0.0.0.0:3001").await?;
    println!("The store room is listening on http://localhost:3001");
    axum::serve(listener, app(Stock::default())).await?;
    Ok(())
}

// Requests without a network.  cargo test --example parts
#[cfg(test)]
mod tests {
    use super::*;
    use axum::body::Body;
    use axum::http::Request;
    use tower::ServiceExt; // brings oneshot

    #[tokio::test]
    async fn a_part_that_never_came_is_a_404() {
        let request = Request::get("/parts/fuse").body(Body::empty()).unwrap();
        let answer = app(Stock::default()).oneshot(request).await.unwrap();
        assert_eq!(answer.status(), StatusCode::NOT_FOUND);
    }
}
