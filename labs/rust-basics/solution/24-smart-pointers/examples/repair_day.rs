// Chapter 24: one day with the board of tags. It compiles once task safety_tags is done.  cargo run --example repair_day
use ch24_smart_pointers::tags::Board;

/// Asha looks at a blade of T12. If it has a crack, she stops early.
fn inspect(board: &Board, cracks: u32) -> Result<String, String> {
    let _tag = board.hang("T12", "Asha");
    println!("  on T12 now: {:?}", board.people("T12"));
    if cracks > 0 {
        return Err(format!("{cracks} cracks, the rope crew has to come"));
    }
    Ok("the blade is fine".to_string())
}

fn main() {
    let board = Board::new();
    println!("may T12 start? {}", board.may_start("T12"));

    let ravi = board.hang("T12", "Ravi");
    println!("{:?}", inspect(&board, 2));
    println!("on T12 now: {:?}, may it start? {}", board.people("T12"), board.may_start("T12"));

    drop(ravi);
    println!("on T12 now: {:?}, may it start? {}", board.people("T12"), board.may_start("T12"));
}
