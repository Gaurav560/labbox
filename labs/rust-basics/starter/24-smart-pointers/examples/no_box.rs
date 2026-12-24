// Chapter 24, broken on purpose: a type that contains itself, without a box.  cargo run --example no_box
enum Route {
    End,
    Stop(u32, Route),
}

fn main() {
    let route = Route::Stop(7, Route::End);
    if let Route::Stop(turbine, _) = route {
        println!("first stop: T{turbine:02}");
    }
}
