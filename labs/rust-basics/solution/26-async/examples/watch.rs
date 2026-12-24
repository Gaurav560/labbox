// Chapter 26, a worked example: reports that keep coming, until the shift is over.  cargo run --example watch
use std::time::Duration;

use tokio::sync::mpsc;
use tokio::time::sleep;

/// The farm's radio: a new report every 200 ms, for as long as somebody listens (made up).
async fn radio(tx: mpsc::Sender<String>) {
    for n in 1.. {
        sleep(Duration::from_millis(200)).await;
        if tx.send(format!("report {n}")).await.is_err() {
            return;
        }
    }
}

#[tokio::main]
async fn main() {
    let (tx, mut rx) = mpsc::channel(10);
    tokio::spawn(radio(tx));

    let shift = sleep(Duration::from_millis(700));
    tokio::pin!(shift);
    loop {
        tokio::select! {
            Some(report) = rx.recv() => println!("{report}"),
            _ = &mut shift => {
                println!("the shift is over");
                break;
            }
        }
    }
}
