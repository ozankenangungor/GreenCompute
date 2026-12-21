use crate::{
    carbon,
    scheduler::{self, Algorithm, Metrics, Task},
};
use serde::{Deserialize, Serialize};

#[derive(Clone)]
struct Rng(u64);
impl Rng {
    fn next(&mut self, max: usize) -> usize {
        self.0 = self
            .0
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        ((self.0 >> 32) as usize) % max
    }
}
/// Construct a feasible witness schedule, then shuffle input order.
/// All tasks are ready at time zero; deadlines are exclusive slot boundaries.
pub fn workload(load_slots: usize, seed: u64) -> Vec<Task> {
    assert!((1..=48).contains(&load_slots));
    let mut rng = Rng(seed);
    let mut tasks = Vec::new();
    let mut used = 0;
    while used < load_slots {
        let duration = 1 + rng.next(4.min(load_slots - used));
        used += duration;
        let slack = rng.next(49 - used);
        let n = tasks.len() + 1;
        tasks.push(Task {
            id: format!("job-{n}"),
            name: format!("Batch job {n}"),
            duration_slots: duration,
            deadline_slot: used + slack,
            power_w: 50 + 25 * rng.next(9) as u32,
        });
    }
    for i in (1..tasks.len()).rev() {
        let j = rng.next(i + 1);
        tasks.swap(i, j);
    }
    tasks
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Trial {
    pub date: String,
    pub load_pct: usize,
    pub seed: u64,
    pub task_count: usize,
    pub algorithm: Algorithm,
    pub metrics: Metrics,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Summary {
    pub load_pct: usize,
    pub algorithm: Algorithm,
    pub trials: usize,
    pub total_emissions_g: f64,
    pub total_energy_kwh: f64,
    pub deadline_misses: usize,
    pub mean_wait_minutes: f64,
    pub mean_planning_us: f64,
    pub reduction_vs_edf_pct: Option<f64>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Experiment {
    pub source: String,
    pub methodology: String,
    pub scenario_count: usize,
    pub run_count: usize,
    pub summaries: Vec<Summary>,
    pub trials: Vec<Trial>,
}
pub fn run() -> Result<Experiment, String> {
    let profiles = carbon::historical()?;
    let mut trials = Vec::new();
    for p in &profiles {
        for (pct, slots) in [(25, 12), (50, 24), (75, 36)] {
            for seed in [101, 202, 303] {
                let tasks = workload(slots, seed);
                let c = scheduler::compare(&tasks, &p.intensities)?;
                for plan in c.plans {
                    trials.push(Trial {
                        date: p.start_utc[..10].into(),
                        load_pct: pct,
                        seed,
                        task_count: tasks.len(),
                        algorithm: plan.algorithm,
                        metrics: plan.metrics,
                    });
                }
            }
        }
    }
    let mut summaries = Vec::new();
    for load in [25, 50, 75] {
        let edf: f64 = trials
            .iter()
            .filter(|t| t.load_pct == load && t.algorithm == Algorithm::Edf)
            .map(|t| t.metrics.emissions_g)
            .sum();
        for algo in [Algorithm::Fifo, Algorithm::Edf, Algorithm::CarbonAware] {
            let rs: Vec<_> = trials
                .iter()
                .filter(|t| t.load_pct == load && t.algorithm == algo)
                .collect();
            let n = rs.len();
            let e: f64 = rs.iter().map(|t| t.metrics.emissions_g).sum();
            summaries.push(Summary {
                load_pct: load,
                algorithm: algo,
                trials: n,
                total_emissions_g: e,
                total_energy_kwh: rs.iter().map(|t| t.metrics.energy_kwh).sum(),
                deadline_misses: rs.iter().map(|t| t.metrics.deadline_misses).sum(),
                mean_wait_minutes: rs.iter().map(|t| t.metrics.mean_wait_minutes).sum::<f64>()
                    / n as f64,
                mean_planning_us: rs.iter().map(|t| t.metrics.planning_us as f64).sum::<f64>()
                    / n as f64,
                reduction_vs_edf_pct: (edf > 0.0).then(|| 100.0 * (edf - e) / edf),
            });
        }
    }
    Ok(Experiment {source:carbon::SOURCE.into(),methodology:"Historical actual-estimate replay with perfect knowledge of the entire day; synthetic workloads; not an operational carbon saving or forecast validation.".into(),scenario_count:trials.len()/3,run_count:trials.len(),summaries,trials})
}
