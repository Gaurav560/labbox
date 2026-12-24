// Chapter 12: a program that uses the library's short path. It compiles only when task re_export is done.
use ch12_modules::farm_summary;

fn main() {
    let summary = farm_summary(&["T31,2026-11-24 10:10,25.6,0", "T31,2026-11-24 10:20,24.8,2390"]);
    println!("{summary:?}");
}
