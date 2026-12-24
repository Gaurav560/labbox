// Chapter 19, a worked example: a function that gives back one of its inputs. It needs no library, so rustc is enough.
/// The longer of two names, or the first one when they are equally long.
fn longer<'a>(a: &'a str, b: &'a str) -> &'a str {
    if b.len() > a.len() { b } else { a }
}

fn main() {
    let first = String::from("anemometer");
    let second = String::from("vane");
    let answer = longer(&first, &second);
    println!("the longer name is {answer}");
}
