// Chapter 19, a worked example: a struct that borrows its texts.  Run it with:  cargo run --example message
/// A message from the crew, like "Asha: T07 needs oil". Both fields point into the text it came from.
#[derive(Debug)]
struct Message<'a> {
    from: &'a str,
    text: &'a str,
}

impl<'a> Message<'a> {
    fn read(line: &'a str) -> Option<Message<'a>> {
        let mut parts = line.split(": ");
        let from = parts.next()?;
        let text = parts.next()?;
        Some(Message { from, text })
    }
}

fn main() {
    let line = String::from("Asha: T07 needs oil");
    if let Some(message) = Message::read(&line) {
        println!("{} says: {}", message.from, message.text);
    }
    println!("{:?}", Message::read("no name here"));

    let mut pieces = "T07 T12".split(' ');
    println!("{:?}, {:?}, {:?}", pieces.next(), pieces.next(), pieces.next());
}
