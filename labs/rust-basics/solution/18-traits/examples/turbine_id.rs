// Chapter 18, a worked example: one type out of another.  Run it with:  cargo run --example turbine_id
use std::str::FromStr;

/// A turbine's number, as a type of its own.
#[derive(Debug, Clone, Copy)]
struct TurbineId(u32);

/// From a number. This can fail: the farm has the turbines 1 to 40.
impl TryFrom<u32> for TurbineId {
    type Error = String;

    fn try_from(number: u32) -> Result<TurbineId, String> {
        if number == 0 || number > 40 {
            return Err(format!("there is no turbine {number}"));
        }
        Ok(TurbineId(number))
    }
}

/// From a text such as "T07". This can fail too, and it is what parse() calls.
impl FromStr for TurbineId {
    type Err = String;

    fn from_str(text: &str) -> Result<TurbineId, String> {
        let Some(digits) = text.strip_prefix('T') else {
            return Err(format!("{text} does not start with T"));
        };
        let Ok(number) = digits.parse::<u32>() else {
            return Err(format!("{digits} is not a number"));
        };
        TurbineId::try_from(number)
    }
}

/// Back to a text. This cannot fail.
impl From<TurbineId> for String {
    fn from(id: TurbineId) -> String {
        format!("T{:02}", id.0)
    }
}

/// Takes a &str as well as a String: everything that can be looked at as a &str.
fn is_turbine(text: impl AsRef<str>) -> bool {
    text.as_ref().parse::<TurbineId>().is_ok()
}

fn main() {
    for text in ["T07", "12", "T1O", "T99"] {
        println!("{text:?} is {:?}", text.parse::<TurbineId>());
    }

    let id = TurbineId(31);
    let first = String::from(id);
    let second: String = id.into();
    println!("from gives {first}, into gives {second}");

    println!("a turbine? {} {}", is_turbine("north"), is_turbine(second));
}
