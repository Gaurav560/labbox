// Chapter 20: this program is broken on purpose. The closure borrows a value that is gone when the function returns.
fn due_after(limit_days: u32) -> impl Fn(u32) -> bool {
    |days_ago: u32| days_ago >= limit_days
}

fn main() {
    println!("{}", due_after(180)(45));
}
