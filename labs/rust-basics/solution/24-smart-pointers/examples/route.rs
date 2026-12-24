// Chapter 24, a worked example: a route that contains the rest of the route.  cargo run --example route
#[derive(Debug)]
enum Route {
    End,
    Stop(u32, Box<Route>),
}

/// The route that visits these turbines, in this order.
fn route(turbines: &[u32]) -> Route {
    match turbines {
        [] => Route::End,
        [first, rest @ ..] => Route::Stop(*first, Box::new(route(rest))),
    }
}

/// The same route as a text. A route contains the rest of the route, so the function calls itself for the rest.
fn in_words(route: &Route) -> String {
    match route {
        Route::End => "back to the office".to_string(),
        Route::Stop(turbine, next) => format!("T{turbine:02}, then {}", in_words(next)),
    }
}

fn main() {
    let morning = route(&[7, 12, 31]);
    println!("{morning:?}");
    println!("{}", in_words(&morning));
    println!("a Route takes {} bytes, a Box {}", size_of::<Route>(), size_of::<Box<Route>>());
}
