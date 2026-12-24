// Chapter 18: one reading, printed for people. It compiles once task impl_display is done.
use ch18_traits::Reading;

fn main() {
    let r = Reading::new("T07", 12.43, 2100.0);
    println!("{r}");
}
