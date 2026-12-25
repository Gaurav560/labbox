use ch24_smart_pointers::*;
use std::cell::RefCell;
use std::rc::Rc;

#[test]
fn labbox_checks() {
    task("build_chain", || {
        trying("chain(&[\"duty phone\"])");
        let one = chain(&["duty phone"]);
        if one.is_none() {
            return Err(fail("a chain of one contact, [\"duty phone\"], gave None. A list with one contact also fits a pattern \
                for \"the first and the rest\", with an empty rest. So a list of exactly one needs an arm of its own, and that arm has to be tried first."));
        }
        if one != Some(Escalation::Call("duty phone".into())) {
            return Err(differs("With one contact the chain is only that person, and nobody comes after.", Some(Escalation::Call("duty phone".into())), one));
        }
        trying("chain(&[\"engineer\", \"manager\", \"hotline\"])");
        let got = chain(&["engineer", "manager", "hotline"]);
        let want = Escalation::CallThen("engineer".into(), Box::new(Escalation::CallThen("manager".into(), Box::new(Escalation::Call("hotline".into())))));
        if got.as_ref() != Some(&want) {
            return Err(differs("With three contacts the first two are each followed by the rest of the chain, in the order of the list.", Some(&want), got.as_ref()));
        }
        let five = ["phone", "engineer", "manager", "hotline", "coast guard"];
        trying(format!("chain(&{five:?})"));
        let got = chain(&five).map(|chain| chain.people());
        if got.as_ref().is_none_or(|people| *people != five) {
            return Err(differs("a chain can have any length. With five contacts, these are the people in the chain, first called first.", five, got.unwrap_or_default()));
        }
        trying("chain(&[])");
        let none = chain(&[]);
        if none.is_some() {
            return Err(differs("Without any contact there is no chain.", None::<Escalation>, none));
        }
        Ok("A chain that contains itself, one Box at a time.".into())
    });
    task("shared_crew", || {
        let crew = Rc::new(RefCell::new(Crew { name: "North".into(), jobs: vec![] }));
        let a = Turbine { id: "T12".into(), crew: Rc::clone(&crew) };
        let b = Turbine { id: "T19".into(), crew: Rc::clone(&crew) };
        a.report_fault("blade inspection");
        b.report_fault("yaw motor noise");
        let jobs = crew.borrow().jobs.clone();
        if jobs.is_empty() {
            return Err(fail("T12 and T19 each reported a fault, but the crew that they share has no jobs. Did the job go to a copy?"));
        }
        if jobs != vec!["T12: blade inspection".to_string(), "T19: yaw motor noise".to_string()] {
            return Err(differs("Two turbines reported to one crew. Its list should have both jobs, in this order and this form.", ["T12: blade inspection", "T19: yaw motor noise"], jobs));
        }
        Ok("Two owners, one crew: Rc shared it, RefCell let each owner change it in turn.".into())
    });
}
