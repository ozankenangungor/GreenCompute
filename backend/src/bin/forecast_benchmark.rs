//! Compare fixed schedules using subsequently archived actual estimates.
//! All algorithms receive identical feasible synthetic tasks; only carbon-aware
//! policies differ in their planning profile.
use greencompute::{
    experiment, forecast_ml,
    scheduler::{self, Plan, Task},
};
use serde::Serialize;

const POLICIES: [&str; 6] = [
    "fifo",
    "edf",
    "ca_daily_naive",
    "ca_weekly_naive",
    "ca_ml",
    "ca_oracle",
];
#[derive(Clone, Serialize)]
struct Score {
    emissions_g: f64,
    energy_kwh: f64,
    mean_wait_minutes: f64,
    deadline_misses: usize,
}
#[derive(Clone, Serialize)]
struct Trial {
    date: String,
    load_pct: usize,
    seed: u64,
    policy: String,
    task_count: usize,
    metrics: Score,
    starts: Vec<usize>,
}
#[derive(Serialize)]
struct Summary {
    period: String,
    load_pct: Option<usize>,
    policy: String,
    trials: usize,
    total_emissions_g: f64,
    total_energy_kwh: f64,
    mean_wait_minutes: f64,
    deadline_misses: usize,
    reduction_vs_edf_pct: Option<f64>,
    improved: usize,
    tied: usize,
    worsened: usize,
}

fn score(plan: &Plan, tasks: &[Task], actual: &[u32]) -> Result<(Score, Vec<usize>), String> {
    let mut slots = [false; 48];
    let mut starts = vec![usize::MAX; tasks.len()];
    let (mut units, mut energy, mut wait, mut misses) = (0u64, 0u64, 0usize, 0usize);
    for p in &plan.placements {
        let i = tasks
            .iter()
            .position(|t| t.id == p.task_id)
            .ok_or("Unknown task")?;
        let t = &tasks[i];
        if starts[i] != usize::MAX
            || p.end_slot > 48
            || p.start_slot >= p.end_slot
            || p.end_slot - p.start_slot != t.duration_slots
            || slots[p.start_slot..p.end_slot].iter().any(|&x| x)
        {
            return Err("Invalid placement".into());
        }
        slots[p.start_slot..p.end_slot].fill(true);
        starts[i] = p.start_slot;
        units += t.power_w as u64
            * actual[p.start_slot..p.end_slot]
                .iter()
                .map(|&v| v as u64)
                .sum::<u64>();
        energy += t.power_w as u64 * t.duration_slots as u64;
        wait += 30 * p.start_slot;
        misses += usize::from(p.end_slot > t.deadline_slot);
    }
    if starts.contains(&usize::MAX) {
        return Err("Missing task".into());
    }
    Ok((
        Score {
            emissions_g: units as f64 / 2000.,
            energy_kwh: energy as f64 / 2000.,
            mean_wait_minutes: wait as f64 / tasks.len() as f64,
            deadline_misses: misses,
        },
        starts,
    ))
}
fn summarize(trials: &[Trial]) -> Vec<Summary> {
    let mut out = vec![];
    for period in ["all", "november", "december"] {
        for load in [None, Some(25), Some(50), Some(75)] {
            let eligible = |t: &&Trial| {
                (period == "all"
                    || (period == "november" && t.date.starts_with("2026-11"))
                    || (period == "december" && t.date.starts_with("2026-12")))
                    && load.is_none_or(|l| l == t.load_pct)
            };
            let base: Vec<_> = trials
                .iter()
                .filter(eligible)
                .filter(|t| t.policy == "edf")
                .collect();
            if base.is_empty() {
                continue;
            }
            let base_total: f64 = base.iter().map(|t| t.metrics.emissions_g).sum();
            for policy in POLICIES {
                let rs: Vec<_> = trials
                    .iter()
                    .filter(eligible)
                    .filter(|t| t.policy == policy)
                    .collect();
                assert_eq!(base.len(), rs.len());
                let (mut improved, mut tied, mut worsened) = (0, 0, 0);
                for (b, r) in base.iter().zip(rs.iter()) {
                    assert_eq!((&b.date, b.load_pct, b.seed), (&r.date, r.load_pct, r.seed));
                    let d = r.metrics.emissions_g - b.metrics.emissions_g;
                    if d.abs() < 1e-8 {
                        tied += 1
                    } else if d < 0. {
                        improved += 1
                    } else {
                        worsened += 1
                    }
                }
                let n = rs.len();
                let e: f64 = rs.iter().map(|t| t.metrics.emissions_g).sum();
                out.push(Summary {
                    period: period.into(),
                    load_pct: load,
                    policy: policy.into(),
                    trials: n,
                    total_emissions_g: e,
                    total_energy_kwh: rs.iter().map(|t| t.metrics.energy_kwh).sum(),
                    mean_wait_minutes: rs.iter().map(|t| t.metrics.mean_wait_minutes).sum::<f64>()
                        / n as f64,
                    deadline_misses: rs.iter().map(|t| t.metrics.deadline_misses).sum(),
                    reduction_vs_edf_pct: if base_total > 0. {
                        Some(100. * (base_total - e) / base_total)
                    } else {
                        None
                    },
                    improved,
                    tied,
                    worsened,
                });
            }
        }
    }
    out
}
fn run(report: serde_json::Value, turkey: bool) -> Result<serde_json::Value, String> {
    let days = forecast_ml::days(&report)?;
    let mut trials = vec![];
    for day in &days {
        for (load, slots) in [(25, 12), (50, 24), (75, 36)] {
            for seed in [101, 202, 303] {
                let tasks = experiment::workload(slots, seed);
                // FIFO and EDF timing does not use carbon values. Score all policies with actual estimates.
                let daily = scheduler::compare(&tasks, &day.daily_naive)?;
                let weekly = scheduler::compare(&tasks, &day.weekly_naive)?;
                let ml = scheduler::compare(&tasks, &day.ml)?;
                let oracle = scheduler::compare(&tasks, &day.actual)?;
                let plans = [
                    &daily.plans[0],
                    &daily.plans[1],
                    &daily.plans[2],
                    &weekly.plans[2],
                    &ml.plans[2],
                    &oracle.plans[2],
                ];
                for (policy, plan) in POLICIES.iter().zip(plans) {
                    let (metrics, starts) = score(plan, &tasks, &day.actual)?;
                    if *policy != "fifo" && metrics.deadline_misses != 0 {
                        return Err("Feasible policy missed deadline".into());
                    }
                    trials.push(Trial {
                        date: day.date.clone(),
                        load_pct: load,
                        seed,
                        policy: (*policy).into(),
                        task_count: tasks.len(),
                        metrics,
                        starts,
                    });
                }
            }
        }
    }
    let summaries = summarize(&trials);
    Ok(
        serde_json::json!({"schema_version":1,"data_manifest_sha256":report["data_manifest_sha256"],
        "description":if turkey {"Retrospective Türkiye evaluation against later hourly Electricity Maps actual estimates held over two scheduler slots; hindsight is not globally optimal. Synthetic jobs; not measured physical emissions."} else {"Retrospective evaluation against later NESO actual estimates; oracle has complete hindsight and is a comparator, not globally optimal. Synthetic jobs; not measured physical emissions."},
        "scenario_count":trials.len()/POLICIES.len(),"run_count":trials.len(),"summaries":summaries,"trials":trials}),
    )
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let turkey = match args.as_slice() {
        [] => false,
        [a] if a == "--turkey" => true,
        [a, _] if a == "--turkey" => true,
        _ => return Err("Usage: forecast_benchmark [--turkey [archive-path]]".into()),
    };
    let report = if turkey {
        if let Some(path) = args.get(1) {
            forecast_ml::load_turkey_archive(std::path::Path::new(path))
                .map_err(std::io::Error::other)?
        } else {
            forecast_ml::turkey_archive().map_err(std::io::Error::other)?
        }
    } else {
        forecast_ml::archive().map_err(std::io::Error::other)?
    };
    println!(
        "{}",
        serde_json::to_string(&run(report, turkey).map_err(std::io::Error::other)?)?
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn hourly_synthetic_report_reuses_scheduler_without_fake_half_hour_variation() {
        let actual: Vec<u32> = (0..24).flat_map(|i| [150 + i * 9, 150 + i * 9]).collect();
        let predicted: Vec<u32> = (0..24).flat_map(|i| [365 - i * 9, 365 - i * 9]).collect();
        let report = serde_json::json!({
            "splits": {"test_start":"2026-11-01","test_end_exclusive":"2026-11-02"},
            "data_manifest_sha256":"synthetic fixture only",
            "test_days":[{"date":"2026-11-01","actual":actual,
                "daily_naive":predicted,"weekly_naive":predicted,"ml":predicted}]
        });
        let result = run(report, true).unwrap();
        assert_eq!(result["scenario_count"], 9);
        assert_eq!(result["run_count"], 54);
        for row in result["trials"].as_array().unwrap() {
            if row["policy"] != "fifo" {
                assert_eq!(row["metrics"]["deadline_misses"], 0);
            }
        }
    }
}
