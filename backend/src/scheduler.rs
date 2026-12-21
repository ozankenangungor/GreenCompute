use serde::{Deserialize, Serialize};
use std::{collections::HashSet, time::Instant};

pub const SLOTS: usize = 48;
pub const SLOT_MINUTES: usize = 30;
const PASSES: usize = 5;

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Task {
    pub id: String,
    pub name: String,
    pub duration_slots: usize,
    /// Exclusive completion boundary, relative to horizon start.
    pub deadline_slot: usize,
    pub power_w: u32,
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Placement {
    pub task_id: String,
    pub start_slot: usize,
    pub end_slot: usize,
    /// Exact internal cost numerator: power_w * summed slot intensity.
    /// Divide by 2000 to obtain grams CO2 for 30-minute slots.
    pub carbon_units: u64,
    pub on_time: bool,
}
#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Algorithm {
    Fifo,
    Edf,
    CarbonAware,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Metrics {
    pub emissions_g: f64,
    pub energy_kwh: f64,
    pub mean_wait_minutes: f64,
    pub deadline_misses: usize,
    pub on_time_pct: f64,
    pub planning_us: u64,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Plan {
    pub algorithm: Algorithm,
    pub placements: Vec<Placement>,
    pub metrics: Metrics,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Comparison {
    pub plans: Vec<Plan>,
    pub reduction_vs_edf_pct: Option<f64>,
}

pub fn validate_task(t: &Task) -> Result<(), String> {
    if t.id.is_empty() || t.id.len() > 100 || t.name.trim().is_empty() || t.name.len() > 120 {
        return Err("Task ID and name must be non-empty and within their length limits.".into());
    }
    if t.duration_slots == 0
        || t.duration_slots > SLOTS
        || t.deadline_slot > SLOTS
        || t.deadline_slot < t.duration_slots
    {
        return Err(format!(
            "Task '{}': duration and deadline must fit within 48 half-hour slots.",
            t.name
        ));
    }
    if !(1..=5000).contains(&t.power_w) {
        return Err("Estimated active power must be between 1 and 5000 W.".into());
    }
    Ok(())
}

pub fn validate(tasks: &[Task], intensity: &[u32]) -> Result<(), String> {
    if intensity.len() != SLOTS || intensity.iter().any(|&i| i > 5000) {
        return Err(
            "Expected exactly 48 non-negative half-hour intensities, each <= 5000 gCO2/kWh.".into(),
        );
    }
    if tasks.len() > SLOTS {
        return Err("At most 48 tasks are supported.".into());
    }
    let mut ids = HashSet::new();
    for t in tasks {
        validate_task(t)?;
        if !ids.insert(&t.id) {
            return Err("Duplicate task ID.".into());
        }
    }
    if tasks.iter().map(|t| t.duration_slots).sum::<usize>() > SLOTS {
        return Err("Total work exceeds the 24-hour single-worker capacity.".into());
    }
    Ok(())
}

fn cost(t: &Task, start: usize, intensity: &[u32]) -> u64 {
    u64::from(t.power_w)
        * intensity[start..start + t.duration_slots]
            .iter()
            .map(|&i| u64::from(i))
            .sum::<u64>()
}

fn pack(tasks: &[Task], order: &[usize]) -> Vec<usize> {
    let mut cursor = 0;
    let mut starts = vec![0; tasks.len()];
    for &i in order {
        starts[i] = cursor;
        cursor += tasks[i].duration_slots;
    }
    starts
}

fn edf_order(tasks: &[Task]) -> Vec<usize> {
    let mut order: Vec<_> = (0..tasks.len()).collect();
    order.sort_by_key(|&i| (tasks[i].deadline_slot, i));
    order
}

/// Starts from a feasible EDD/EDF schedule. Move one whole task at a time
/// to a vacant contiguous interval only if its exact cost strictly decreases.
/// Reverse-deadline order and earliest tied start are deterministic.
fn improve(
    tasks: &[Task],
    intensity: &[u32],
    order: &[usize],
    mut starts: Vec<usize>,
) -> Vec<usize> {
    let mut occupied = [false; SLOTS];
    for (i, t) in tasks.iter().enumerate() {
        occupied[starts[i]..starts[i] + t.duration_slots].fill(true);
    }
    for _ in 0..PASSES {
        let mut changed = false;
        for &i in order.iter().rev() {
            let t = &tasks[i];
            let old = starts[i];
            occupied[old..old + t.duration_slots].fill(false);
            let mut best = old;
            let mut best_cost = cost(t, old, intensity);
            for start in 0..=t.deadline_slot - t.duration_slots {
                if occupied[start..start + t.duration_slots].iter().any(|&x| x) {
                    continue;
                }
                let c = cost(t, start, intensity);
                if c < best_cost || (c == best_cost && c < cost(t, old, intensity) && start < best)
                {
                    best = start;
                    best_cost = c;
                }
            }
            starts[i] = best;
            occupied[best..best + t.duration_slots].fill(true);
            changed |= best != old;
        }
        if !changed {
            break;
        }
    }
    starts
}

fn make_plan(
    algo: Algorithm,
    tasks: &[Task],
    intensity: &[u32],
    starts: &[usize],
    elapsed: u64,
) -> Plan {
    let mut placements: Vec<_> = tasks
        .iter()
        .enumerate()
        .map(|(i, t)| {
            let end = starts[i] + t.duration_slots;
            Placement {
                task_id: t.id.clone(),
                start_slot: starts[i],
                end_slot: end,
                carbon_units: cost(t, starts[i], intensity),
                on_time: end <= t.deadline_slot,
            }
        })
        .collect();
    placements.sort_by_key(|p| p.start_slot);
    let n = tasks.len();
    let misses = placements.iter().filter(|p| !p.on_time).count();
    let metrics = Metrics {
        emissions_g: placements.iter().map(|p| p.carbon_units).sum::<u64>() as f64 / 2000.0,
        energy_kwh: tasks
            .iter()
            .map(|t| u64::from(t.power_w) * t.duration_slots as u64)
            .sum::<u64>() as f64
            / 2000.0,
        mean_wait_minutes: if n == 0 {
            0.0
        } else {
            starts.iter().sum::<usize>() as f64 * SLOT_MINUTES as f64 / n as f64
        },
        deadline_misses: misses,
        on_time_pct: if n == 0 {
            100.0
        } else {
            100.0 * (n - misses) as f64 / n as f64
        },
        planning_us: elapsed,
    };
    Plan {
        algorithm: algo,
        placements,
        metrics,
    }
}

pub fn compare(tasks: &[Task], intensity: &[u32]) -> Result<Comparison, String> {
    validate(tasks, intensity)?;
    let t0 = Instant::now();
    let fifo = pack(tasks, &(0..tasks.len()).collect::<Vec<_>>());
    let fifo_time = t0.elapsed().as_micros() as u64;

    let t0 = Instant::now();
    let order = edf_order(tasks);
    let edf = pack(tasks, &order);
    if tasks
        .iter()
        .enumerate()
        .any(|(i, t)| edf[i] + t.duration_slots > t.deadline_slot)
    {
        return Err("No feasible schedule exists for all tasks under the current single-worker, all-ready model. Relax deadlines or remove work.".into());
    }
    let edf_time = t0.elapsed().as_micros() as u64;

    let t0 = Instant::now();
    let order = edf_order(tasks);
    let initial = pack(tasks, &order);
    let carbon = improve(tasks, intensity, &order, initial);
    let carbon_time = t0.elapsed().as_micros() as u64;
    let plans = vec![
        make_plan(Algorithm::Fifo, tasks, intensity, &fifo, fifo_time),
        make_plan(Algorithm::Edf, tasks, intensity, &edf, edf_time),
        make_plan(
            Algorithm::CarbonAware,
            tasks,
            intensity,
            &carbon,
            carbon_time,
        ),
    ];
    let base = plans[1].metrics.emissions_g;
    let reduction_vs_edf_pct =
        (base > 0.0).then(|| 100.0 * (base - plans[2].metrics.emissions_g) / base);
    Ok(Comparison {
        plans,
        reduction_vs_edf_pct,
    })
}
