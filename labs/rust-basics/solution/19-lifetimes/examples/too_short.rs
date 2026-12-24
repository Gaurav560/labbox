// Chapter 19: this program is broken on purpose. The LogLine lives longer than the line it points into.
use ch19_lifetimes::LogLine;

fn main() {
    let first;
    {
        let line = String::from("T07,2026-11-24 10:10,12.4,2100");
        first = LogLine::parse(&line);
    }
    println!("{first:?}");
}
