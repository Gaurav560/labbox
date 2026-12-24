//! Your tests for Windwatch. Run them with:  cargo test
use ch22_testing::{parse, power_curve};

#[test]
fn power_curve_edges() {
    // TODO (task test_curve): assert what the power curve gives at its edges, and once in the middle.
    todo!("check values like {}", power_curve(25.0))
}

#[test]
fn parse_rejects_broken_lines() {
    // TODO (task test_parse): assert what parse gives for a good line, for a short one, and for a power that is no number.
    todo!("check answers like {:?}", parse("T07"))
}
