//! Chapter 24: the tags on the board in the control room. As long as a tag hangs there for a turbine, nobody may start it.
use std::cell::RefCell;
use std::rc::Rc;

/// All tags that hang on the board now, as (turbine, person), the oldest first. The board and its tags share this one list.
type Tags = Rc<RefCell<Vec<(String, String)>>>;

pub struct Board {
    tags: Tags,
}

impl Board {
    pub fn new() -> Board {
        Board { tags: Rc::new(RefCell::new(Vec::new())) }
    }

    /// Hangs a tag for this person on this turbine.
    pub fn hang(&self, turbine: &str, person: &str) -> Tag {
        let entry = (turbine.to_string(), person.to_string());
        self.tags.borrow_mut().push(entry.clone());
        Tag { tags: Rc::clone(&self.tags), entry }
    }

    /// Who works on this turbine now, in the order in which they came.
    pub fn people(&self, turbine: &str) -> Vec<String> {
        let tags = self.tags.borrow();
        tags.iter().filter(|(t, _)| t == turbine).map(|(_, person)| person.clone()).collect()
    }

    pub fn may_start(&self, turbine: &str) -> bool {
        self.people(turbine).is_empty()
    }
}

/// One tag. It hangs on the board for as long as this value lives.
pub struct Tag {
    tags: Tags,
    entry: (String, String),
}

impl Drop for Tag {
    fn drop(&mut self) {
        let mut tags = self.tags.borrow_mut();
        if let Some(place) = tags.iter().position(|tag| *tag == self.entry) {
            tags.remove(place); // only this one: the same person may have a second tag there
        }
    }
}
