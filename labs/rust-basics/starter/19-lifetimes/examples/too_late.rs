// Chapter 19: this program is broken on purpose. It uses the answer after one of the two names is gone.
fn longer<'a>(a: &'a str, b: &'a str) -> &'a str {
    if b.len() > a.len() { b } else { a }
}

fn main() {
    let first = String::from("anemometer");
    let answer;
    {
        let second = String::from("vane");
        answer = longer(&first, &second);
    }
    println!("the longer name is {answer}");
}
