:::step{type=story title="Forty turbines in one log"}
The farm's log mixes all 40 turbines, line after line: T07, then T12, then T31, then T07 again. The control room
wants totals **per turbine**: how many kWh did each one make today? And it wants to know which turbines said
**nothing at all**, because a turbine that stops reporting may have lost power, or its radio, or worse.

A list is the wrong shape for both questions. Looking up "T07's total so far" in a list means searching it every time.
What Windwatch needs is a **map** from turbine id to total, where finding a key takes the same short time whether the
map holds 4 turbines or 4 million keys, and a **set** of the turbines it has heard from.

:::mission
Add up each turbine's energy in a HashMap, then find the farm's silent turbines with a HashSet.
:::
:::

:::step{type=concept title="HashMap: keys to values" file="14-hashmap/examples/faults.rs" line="2-18"}
A `HashMap<K, V>` keeps a **value** for each **key**. Here the key is a turbine's id, a `String`, and the value is a
number:

| Want | Write |
|---|---|
| a new, empty map | `HashMap::new()` |
| put a value in, or replace it | `map.insert(key, value)` |
| read a value | `map.get("T07")`: `Some(&value)`, or `None` when the key is missing |
| read a value that is surely there | `map["T07"]`: panics when the key is missing |
| how many keys | `map.len()` |
| find a key's place, and create it if it is new | `map.entry(key).or_insert(start)` |

The last one is the tool for counting and adding up. This program counts how many faults each turbine had:

```rust
use std::collections::HashMap;

let faults = ["T07", "T12", "T07", "T31", "T07", "T12"];

let mut counts: HashMap<String, u32> = HashMap::new();
for turbine in faults {
    *counts.entry(turbine.to_string()).or_insert(0) += 1;
}
```

Read the line in the loop from left to right, but leave the star for the end:

- `counts.entry(turbine.to_string())` finds this turbine's place in the map. The map owns its keys, so the key is a
  `String`.
- `.or_insert(0)` puts a 0 there, but only when the place is new. In both cases it gives you a `&mut u32`: a mutable
  reference to the number **inside** the map.
- The star reaches that number (chapter 7), and `+= 1` changes it.

So the first fault of a turbine and every later one need the same single line.

```rust
println!("T07 had {} faults", counts["T07"]);
println!("get T12: {:?}, get T40: {:?}", counts.get("T12"), counts.get("T40"));
println!("{} turbines had a fault", counts.len());

counts.insert("T07".to_string(), 0);
println!("after the repair, T07 has {}", counts["T07"]);
```

```bash run
cd /workspace/14-hashmap && cargo run -q --example faults
```

```text
T07 had 3 faults
get T12: Some(2), get T40: None
3 turbines had a fault
after the repair, T07 has 0
```

T40 had no fault, so it is not in the map: `get` says `None`. And `insert` replaced T07's 3 with a 0.
:::

:::step{type=task task=energy_by_turbine title="Your turn: energy per turbine" file="14-hashmap/src/lib.rs" line="4-16"}
Finish `energy_by_turbine(lines)`. It returns a map from turbine id to the energy that turbine made, in kWh. Every line is
one reading, and the turbine kept that power for ten minutes. A turbine that ran at 2,100 kW for ten minutes made
2,100 × 10 / 60 = 350 kWh.

| The lines | The map |
|---|---|
| T07 with 2100, T12 with 140, T07 with 2180 | T07: 713.3, T12: 23.3 |
| a line whose power is not a number | nothing is added |
| a broken line | nothing is added |

Look at the loop first. The two lines with `let ... else` are chapter 11's gates, with `continue` instead of `return`: a
broken line skips to the next line of the loop. (`_` in the pattern means "there is a field here, and I do not need it".)
After the gates you have `turbine`, a text, and `kw`, a number. What is missing is the line that adds this reading to its
turbine's total.

```bash run
cd /workspace/14-hashmap && cargo run -q
```

You should see four totals, with `T07: 1086.7 kWh` among them, in any order. Then the program stops at the next task's
`todo!`.

The usual slip, tried on this lab's machine: putting each reading in with `insert`. It **replaces** the value, so every
turbine keeps only its last reading. T07 then shows 373.3 kWh, the energy of its last ten minutes, and not 1086.7.

Press **Check**.
:::

:::step{type=history title="Finding things without searching"}
:::before{title="Searching every time"}
Finding a record by its key in a list means comparing it with every entry. A list of a million turbines' readings is
a million comparisons per lookup.
:::

In **1953** Hans Peter Luhn, at IBM, described **hashing**: turn the key into a number (its **hash**), and use that
number to pick a slot directly. Finding a key then takes about the same time however many keys there are. Hash tables
became the workhorse of compilers, databases and caches. In **2011**, researchers showed that a web server whose hash
function an attacker could predict could be slowed to a crawl by keys chosen to land in the same slot. Rust's
`HashMap` uses **SipHash** with a random key chosen when the program starts, which defends against that, and is why
its order changes from run to run.

:::solved
**Lookups in constant time**, safe against keys chosen to collide.
:::

:::timeline
- **1953** Luhn: hashing at IBM.
- **2011** Hash-flooding attacks on web servers.
- **2015** Rust's HashMap: random SipHash keys from the start.
:::
:::

:::step{type=concept title="HashSet: is it in there?" file="14-hashmap/examples/seen.rs" line="2-18"}
A `HashSet<T>` is a map with keys only. It keeps each value once, and it answers "is it in there?" in one step. This
program looks for messages that a turbine's radio sent twice:

```rust
use std::collections::HashSet;

let mut seen: HashSet<&str> = HashSet::new();
for message in ["T07 10:10", "T12 10:10", "T07 10:10", "T07 10:20"] {
    if seen.contains(message) {
        println!("again: {message}");
    } else {
        seen.insert(message);
    }
}
println!("{} different messages", seen.len());
```

Often you have a list already, and want a set of it. One line turns the list into a set:

```rust
let list = ["T07", "T12", "T07"];
let turbines: HashSet<&str> = list.iter().copied().collect();
println!("{} names in the list, {} in the set", list.len(), turbines.len());
```

`.iter()` walks through the list, `.copied()` takes each `&str` out as it is, and `.collect()` gathers them. Into what? Into
the type you wrote on the left, a `HashSet<&str>`. Chapter 21 is about these methods; here it is enough to know what the
line does.

```bash run
cd /workspace/14-hashmap && cargo run -q --example seen
```

```text
again: T07 10:10
3 different messages
3 names in the list, 2 in the set
```

| Want | Use |
|---|---|
| a value per key | `HashMap<K, V>` |
| "is it there?" | `HashSet<T>` |
| keys in sorted order | `BTreeMap<K, V>`, `BTreeSet<T>` |
:::

:::step{type=task task=silent_turbines title="Your turn: the silent turbines" file="14-hashmap/src/lib.rs" line="18-23"}
Finish `silent_turbines(farm, reported)`. `farm` lists all the turbines, `reported` lists the ones that sent a reading,
one id for each reading. Return the turbines that sent nothing, as a sorted `Vec<String>`.

| `farm` | `reported` | Return |
|---|---|---|
| T01, T02, T03, T04 | T03, T01, T03 | T02, T04 |
| T04, T01, T02 | T01 | T02, T04: sorted, although the farm's list is not |
| T01 | T01 | an empty vector |

The first line of the function is written: it turns `reported` into a set called `heard`. Go through the farm, keep every
turbine that the set does not contain, and sort at the end. The vector owns its texts, so each id has to become a `String`.
"Not" is written `!` in Rust, in front of the condition.

```bash run
cd /workspace/14-hashmap && cargo run -q
```

The last line should be `36 of 40 turbines are silent; the first five: ["T01", "T02", "T03", "T04", "T05"]`.

The usual slip: forgetting the sort. This program would not show it, because its farm list is in order already. The
check gives a farm that is not.

Press **Check**.
:::

:::step{type=try title="The same program, two different orders"}
```bash run
cd /workspace/14-hashmap && cargo run -q
```

One run on this lab's machine printed this:

```text
HashMap, in its own order:
  T31: 416.7 kWh
  T07: 1086.7 kWh
  T19: 50.8 kWh
  T12: 50.8 kWh
BTreeMap, sorted by key: {"T07": 1086.6666666666665, "T12": 50.83333333333333, "T19": 50.833333333333336, "T31": 416.6666666666667}
T07 made 1086.7 kWh; T40 made None
36 of 40 turbines are silent; the first five: ["T01", "T02", "T03", "T04", "T05"]
```

Run it again. The next run printed the same last three lines, and this at the top:

```
HashMap, in its own order:
  T12: 50.8 kWh
  T31: 416.7 kWh
  T19: 50.8 kWh
  T07: 1086.7 kWh
```

We ran it five times and got five orders. The totals are identical; the **order** is not. A `HashMap` keeps no order, and
Rust's picks a new random hash key each run, on purpose. Never rely on a `HashMap`'s order: when people will read it,
collect it into a `BTreeMap` (sorted by key), as the next line did.

T12 and T19 made the same energy, 50.8 kWh, in different ways: T12 sent two weak readings (140 and 165 kW), T19 one
reading of 305. `energy.get("T40")` gave `None`: T40 never reported. And in this small sample only 4 of the 40 turbines
reported, so 36 are on the silent list; on a real day, any turbine on that list is a phone call.

:::diagram{name="rs-entry"}
Each line finds its turbine's slot by hash; the first reading creates it at zero, later ones add to it.
:::
:::

:::step{type=predict title="Guess first"}
:::question
`let mut m = HashMap::new(); m.insert("T07", 1); m.insert("T07", 2);` What are `m.len()` and `m["T07"]`?
:::
- [ ] 2 and 1: both entries are kept, and the older one is found
- [x] 1 and 2: the second insert replaced the value
- [ ] 1 and 1: the key is taken, so the second insert does nothing
:::explain
A key appears once. `insert` gives back the old value (`Some(1)`), so you can tell that it replaced one.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why might two runs of the same program print a HashMap in different orders?
:::
- [x] Its hash function gets a new random key in each run
- [ ] It sorts its keys by the time at which they were last used
- [ ] The operating system gives the program other memory each time
:::explain
The random key is there on purpose: it protects against attackers who choose keys that land in the same slot. Use a
`BTreeMap`, or sort the keys, whenever order matters.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does `entry(k).or_insert(0.0)` give back?
:::
- [ ] A copy of the value, which you change and insert again
- [ ] `Some(value)` for a known key, and `None` for a new one
- [x] A `&mut` to the value inside the map
:::explain
For a new key the value is created first, here at 0.0. Because you get a reference into the map, and not a copy, a star and
`+=` change the total that the map keeps.
:::
:::

:::step{type=deep-dive title="Go deeper: maps and sets in practice"}
**Keys must be hashable.** Any type with `#[derive(Hash, Eq, PartialEq)]` can be a key; `f64` cannot (NaN again).

**Set operations.** `a.difference(&b)`, `a.intersection(&b)` and `a.union(&b)` work on whole sets at once:
`silent_turbines` is `farm` minus `heard`.

**Lists as values.** A value can be a `Vec`: `readings.entry(id).or_insert_with(Vec::new).push(kw)` collects all readings of
each turbine. `or_insert_with` takes a function, and calls it only when the key is new.
:::

:::step{type=recap}
You can now:

- keep a value per key in a `HashMap`, and add to it with `entry().or_insert()`;
- answer "have we seen it?" with a `HashSet`;
- choose `BTreeMap` when order matters;
- explain why a `HashMap`'s order changes from run to run.

Next, chapter 15: errors you can handle, with `Result` and `?`.

:::photo{src="/lesson-images/rust/rs-14-notes.webp" alt="Handwritten notes about maps and sets: HashMap: key -> value; entry().or_insert(0.0); HashSet: is it there?; No order! Use BTreeMap; Silent turbine = call someone" ai="true"}
One page of notes for this chapter.
:::
:::
