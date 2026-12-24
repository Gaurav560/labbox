//! Chapter 14: maps and sets.
use std::collections::{HashMap, HashSet};

/// Energy made by each turbine, in kWh, from log lines "T07,time,wind,kW" (one every ten minutes).
/// Broken lines are skipped.
pub fn energy_by_turbine(lines: &[&str]) -> HashMap<String, f64> {
    let mut energy: HashMap<String, f64> = HashMap::new();
    for line in lines {
        let parts: Vec<&str> = line.split(',').collect();
        let [turbine, _, _, kw] = parts[..] else { continue };
        let Ok(kw) = kw.trim().parse::<f64>() else { continue };
        // TODO (task energy_by_turbine): add the energy of these ten minutes to this turbine's total in the map.
        todo!("add ten minutes at {kw} kW for {turbine} to the map {:?}", &mut energy)
    }
    energy
}

/// The turbines of the farm that sent no reading at all, sorted: they may have lost power or their radio.
pub fn silent_turbines(farm: &[&str], reported: &[&str]) -> Vec<String> {
    let heard: HashSet<&str> = reported.iter().copied().collect();
    // TODO (task silent_turbines): return the turbines of the farm that are not in the set, sorted.
    todo!("the ids of {farm:?} that are not in {heard:?}")
}
