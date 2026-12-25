use ch24_smart_pointers::tags::Board;
use std::mem::ManuallyDrop;

/// A tag that goes only when the check says so. When the check stops half way, the tags that are left do nothing: a second panic on top of the first
/// one would end the whole program, and nobody could read the reason.
fn keep<T>(tag: T) -> ManuallyDrop<T> {
    ManuallyDrop::new(tag)
}

fn gone<T>(tag: ManuallyDrop<T>, whose: &str) {
    trying(format!("drop() for {whose}"));
    drop(ManuallyDrop::into_inner(tag));
}

/// Is the board right for this turbine? `story` is what happened to the board so far. `why` says what a wrong list of people may come from.
fn look(board: &Board, turbine: &str, want: &[&str], story: &str, why: impl Fn(&[String]) -> String) -> Result<(), Fail> {
    let before = story.trim_end_matches('.');
    trying(format!("people({turbine:?}). {before}"));
    let people: Vec<String> = board.people(turbine).iter().map(|person| person.to_string()).collect();
    if people != want {
        return Err(differs(&format!("{story} {} This is people({turbine:?}):", why(&people)), want, people));
    }
    trying(format!("may_start({turbine:?}). {before}"));
    let (may, should) = (board.may_start(turbine), want.is_empty());
    if may != should {
        let left = if should { "nobody has a tag there" } else { "somebody still has a tag there" };
        return Err(differs(&format!("{story} people({turbine:?}) is right, and {left}. This is may_start({turbine:?}):"), should, may));
    }
    Ok(())
}

/// A tag has gone and still hangs on the board. Where does that come from?
fn still_there() -> &'static str {
    let code = source("tags.rs");
    if !code.contains("Drop for") {
        "It still hangs on the board. Nobody calls a method for it: the tag has to take itself off, at the moment when the value goes."
    } else if code.contains("Drop for Board") {
        "It still hangs on the board. Your `Drop` belongs to the Board, and the board is still there. What goes here is a Tag."
    } else {
        "It still hangs on the board, although your Tag has a `Drop`. Does that change the list of the board itself, or a copy of it?"
    }
}

#[test]
fn labbox_checks() {
    task("safety_tags", || {
        trying("Board::new()");
        let board = Board::new();
        // A macro and not a closure: it takes every signature of `hang` that the lesson's lines compile with, also one that keeps the texts it gets.
        macro_rules! hang {
            ($turbine:expr, $person:expr) => {{
                trying(format!("hang({:?}, {:?})", $turbine, $person));
                keep(board.hang($turbine, $person))
            }};
        }
        look(&board, "T12", &[], "The board is new.", |_| "Nobody has hung a tag on it.".into())?;

        // one tag
        let asha = hang!("T12", "Asha");
        look(&board, "T12", &["Asha"], "Asha has hung a tag on T12.", |people| {
            if people.is_empty() {
                "It is not on the board. It has to hang there for as long as the Tag lives that `hang` gives back. (A Tag that is only made inside of \
                 `hang` goes at its end.)".into()
            } else {
                "The list has one name for each tag, the one that `hang` got.".into()
            }
        })?;
        look(&board, "T19", &[], "Asha has hung a tag on T12, and nobody works on T19.", |_| "Her tag is for T12 only.".into())?;
        let story = "Asha has hung a tag on T12, and then the tag went, with `drop(tag)`.";
        gone(asha, "Asha's tag on T12");
        look(&board, "T12", &[], story, |_| still_there().into())?;

        // two people on one turbine; the one who came first goes first
        let (asha, ravi) = (hang!("T12", "Asha"), hang!("T12", "Ravi"));
        look(&board, "T12", &["Asha", "Ravi"], "Asha has hung a tag on T12, and after her Ravi.", |people| {
            if people.len() == 2 { "Who came first stands first.".into() } else { "Both tags hang there now, and the list has one name for each.".into() }
        })?;
        let story = "Asha and then Ravi have hung a tag on T12, and Asha's went.";
        gone(asha, "Asha's tag on T12");
        look(&board, "T12", &["Ravi"], story, |people| match people {
            [] => "Ravi's went with it, and he is still up there. A tag takes only itself off the board.".into(),
            [left] if left == "Asha" => "Ravi's was taken off, and hers was left. The tag that goes need not be the one that came last.".into(),
            _ => still_there().into(),
        })?;
        gone(ravi, "Ravi's tag on T12, after Asha's had gone");
        look(&board, "T12", &[], "Asha and then Ravi have hung a tag on T12. Asha's went, and then Ravi's.", |_| {
            "Asha's took itself off the board, and Ravi's, which was behind it, did not. When one tag goes, those behind it move up. So a place in the list \
             that a tag remembers can be the wrong one later.".into()
        })?;

        // one person on two turbines
        let (first, second) = (hang!("T12", "Asha"), hang!("T19", "Asha"));
        gone(first, "Asha's tag on T12, while she has one on T19 as well");
        let story = "Asha has hung a tag on T12 and one on T19, and the one on T12 went.";
        look(&board, "T12", &[], story, |_| still_there().into())?;
        look(&board, "T19", &["Asha"], story, |_| "The one on T19 has to stay: a tag takes only itself off the board.".into())?;
        gone(second, "Asha's tag on T19");
        look(&board, "T19", &[], "Asha has hung a tag on T12 and one on T19, and both have gone.", |_| still_there().into())?;

        // the same person twice on the same turbine
        let (first, second) = (hang!("T12", "Asha"), hang!("T12", "Asha"));
        look(&board, "T12", &["Asha", "Asha"], "Asha has hung two tags on T12.", |_| "The list has one name for each tag, so hers stands there twice.".into())?;
        gone(first, "the first of two tags that Asha has on T12");
        look(&board, "T12", &["Asha"], "Asha has hung two tags on T12, and one of them went.", |people| {
            if people.is_empty() { "The other one has to stay. When a tag looks for itself by turbine and name, it finds two here.".into() } else { still_there().into() }
        })?;
        gone(second, "the second of two tags that Asha had on T12");
        look(&board, "T12", &[], "Asha has hung two tags on T12, and both have gone.", |_| still_there().into())?;

        // five people; the second and the fourth go
        let [asha, ravi, nila, kiran, dev] = ["Asha", "Ravi", "Nila", "Kiran", "Dev"].map(|person| hang!("T12", person));
        gone(ravi, "the second of five tags on T12");
        gone(kiran, "the fourth of five tags on T12, after the second had gone");
        let story = "Asha, Ravi, Nila, Kiran and Dev have hung a tag on T12, one after the other. Ravi's went, and then Kiran's.";
        look(&board, "T12", &["Asha", "Nila", "Dev"], story, |people| {
            let mut sorted = people.to_vec();
            sorted.sort();
            if sorted == ["Asha", "Dev", "Nila"] {
                "The right people are left, and not in the order in which they came.".into()
            } else {
                "Other tags were taken off than these two. When one tag goes, those behind it move up. So a place in the list that a tag remembers can \
                 be another one's place later.".into()
            }
        })?;
        gone(nila, "Nila's tag on T12");
        gone(asha, "Asha's tag on T12");
        gone(dev, "the last of five tags on T12");
        look(&board, "T12", &[], "Five people had a tag on T12, and all five have gone.", |_| still_there().into())?;

        // names that begin alike
        let (ravi, asha, rao) = (hang!("T1", "Ravi"), hang!("T12", "Asha"), hang!("T12", "Asha Rao"));
        let story = "Ravi has hung a tag on T1, Asha and Asha Rao one each on T12.";
        look(&board, "T1", &["Ravi"], story, |_| "T1 and T12 are two turbines, although one name begins like the other.".into())?;
        look(&board, "T12", &["Asha", "Asha Rao"], story, |_| "T1 and T12 are two turbines, although one name begins like the other.".into())?;
        gone(asha, "Asha's tag on T12, while Asha Rao has one there as well");
        let story = "Ravi has hung a tag on T1, Asha and Asha Rao one each on T12, and Asha's went.";
        look(&board, "T12", &["Asha Rao"], story, |_| "Asha and Asha Rao are two people, although one name begins like the other.".into())?;
        look(&board, "T1", &["Ravi"], story, |_| "Ravi's tag on T1 has to stay.".into())?;
        gone(rao, "Asha Rao's tag on T12");
        gone(ravi, "Ravi's tag on T1");

        // two boards
        trying("Board::new() for a second board");
        let other = Board::new();
        let asha = hang!("T12", "Asha");
        look(&other, "T12", &[], "There are two boards. Asha has hung a tag for T12 on the first one, and this is the second one.", |_| "Each board has its own tags.".into())?;
        gone(asha, "Asha's tag on the first board");
        Ok("However the work on a turbine ends, its tag goes off the board, and nobody has to think of it. The locks of the next chapter work in the same way.".into())
    });
}
