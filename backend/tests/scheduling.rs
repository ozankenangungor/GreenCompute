use greencompute::{
    carbon, experiment,
    scheduler::{self, SLOTS, Task},
};
fn task(id: &str, d: usize, deadline: usize, p: u32) -> Task {
    Task {
        id: id.into(),
        name: id.into(),
        duration_slots: d,
        deadline_slot: deadline,
        power_w: p,
    }
}
#[test]
fn empty() {
    let c = scheduler::compare(&[], &[100; SLOTS]).unwrap();
    assert_eq!(c.plans[2].placements.len(), 0);
    assert_eq!(c.reduction_vs_edf_pct, None);
}
#[test]
fn one_slot_moves() {
    let mut ci = [200; SLOTS];
    ci[4] = 50;
    let c = scheduler::compare(&[task("a", 1, 10, 200)], &ci).unwrap();
    assert_eq!(c.plans[2].placements[0].start_slot, 4);
    assert_eq!(c.plans[2].metrics.emissions_g, 5.0);
}
#[test]
fn contiguous_cost() {
    let mut ci = [200; SLOTS];
    ci[2] = 0;
    ci[3] = 500;
    ci[4] = 40;
    ci[5] = 50;
    let c = scheduler::compare(&[task("a", 2, 8, 1000)], &ci).unwrap();
    assert_eq!(c.plans[2].placements[0].start_slot, 4);
    assert_eq!(c.plans[2].metrics.emissions_g, 45.0);
}
#[test]
fn flat_no_fake_gain() {
    let c = scheduler::compare(&[task("a", 3, 8, 150)], &[100; SLOTS]).unwrap();
    assert_eq!(c.reduction_vs_edf_pct, Some(0.0));
    assert_eq!(c.plans[2].placements[0].start_slot, 0);
}
#[test]
fn zero_profile_no_division() {
    let c = scheduler::compare(&[task("a", 1, 1, 10)], &[0; SLOTS]).unwrap();
    assert_eq!(c.reduction_vs_edf_pct, None);
}
#[test]
fn deadline_exclusive() {
    let mut ci = [200; SLOTS];
    ci[1] = 0;
    let c = scheduler::compare(&[task("a", 1, 1, 200)], &ci).unwrap();
    assert_eq!(c.plans[2].placements[0].end_slot, 1);
}
#[test]
fn fifo_can_miss() {
    let c = scheduler::compare(
        &[task("long", 4, 20, 100), task("short", 1, 1, 100)],
        &[100; SLOTS],
    )
    .unwrap();
    assert_eq!(c.plans[0].metrics.deadline_misses, 1);
    assert_eq!(c.plans[1].metrics.deadline_misses, 0);
}
#[test]
fn infeasible() {
    assert!(
        scheduler::compare(&[task("a", 2, 2, 100), task("b", 2, 2, 100)], &[100; SLOTS]).is_err()
    );
}
#[test]
fn invalid_duration() {
    assert!(scheduler::compare(&[task("a", 0, 4, 100)], &[100; SLOTS]).is_err());
}
#[test]
fn invalid_deadline() {
    assert!(scheduler::compare(&[task("a", 3, 2, 100)], &[100; SLOTS]).is_err());
}
#[test]
fn invalid_power() {
    assert!(scheduler::compare(&[task("a", 1, 4, 0)], &[100; SLOTS]).is_err());
}
#[test]
fn excessive_capacity() {
    assert!(
        scheduler::compare(
            &[task("a", 30, 48, 100), task("b", 30, 48, 100)],
            &[100; SLOTS]
        )
        .is_err()
    );
}
#[test]
fn duplicate_ids() {
    assert!(
        scheduler::compare(&[task("a", 1, 4, 100), task("a", 1, 5, 100)], &[100; SLOTS]).is_err()
    );
}
#[test]
fn incomplete_data() {
    assert!(scheduler::compare(&[], &[100; 47]).is_err());
}
#[test]
fn unreasonable_intensity() {
    assert!(scheduler::compare(&[], &[5001; 48]).is_err());
}
#[test]
fn historical_dataset() {
    let p = carbon::historical().unwrap();
    assert_eq!(p.len(), 30);
    assert_eq!(p[0].start_utc, "2026-11-01T00:00:00+00:00");
    assert!(p.iter().all(|p| p.intensities.len() == 48));
}
#[test]
fn exact_capacity() {
    let tasks = [task("a", 48, 48, 100)];
    let c = scheduler::compare(&tasks, &[100; 48]).unwrap();
    assert_eq!(c.plans[2].placements[0].end_slot, 48);
    assert_eq!(c.plans[2].metrics.energy_kwh, 2.4);
}
#[test]
fn property_all_trials() {
    for p in carbon::historical().unwrap() {
        for slots in [12, 24, 36] {
            for seed in [101, 202, 303] {
                let tasks = experiment::workload(slots, seed);
                let c = scheduler::compare(&tasks, &p.intensities).unwrap();
                let carbon = &c.plans[2];
                for plan in &c.plans {
                    assert_eq!(plan.placements.len(), tasks.len());
                    assert!(
                        plan.placements
                            .windows(2)
                            .all(|w| w[0].end_slot <= w[1].start_slot)
                    );
                    let ids: std::collections::HashSet<_> =
                        plan.placements.iter().map(|p| &p.task_id).collect();
                    assert_eq!(ids.len(), tasks.len());
                    for placement in &plan.placements {
                        let t = tasks.iter().find(|t| t.id == placement.task_id).unwrap();
                        assert_eq!(placement.end_slot - placement.start_slot, t.duration_slots);
                        assert_eq!(
                            placement.carbon_units,
                            u64::from(t.power_w)
                                * p.intensities[placement.start_slot..placement.end_slot]
                                    .iter()
                                    .map(|&x| u64::from(x))
                                    .sum::<u64>()
                        );
                    }
                    assert_eq!(plan.metrics.energy_kwh, c.plans[1].metrics.energy_kwh);
                }
                assert!(carbon.placements.iter().all(|p| p.on_time));
                assert_eq!(carbon.metrics.deadline_misses, 0);
                assert!(carbon.metrics.emissions_g <= c.plans[1].metrics.emissions_g);
                let rerun = scheduler::compare(&tasks, &p.intensities).unwrap();
                assert_eq!(carbon.placements, rerun.plans[2].placements);
            }
        }
    }
}
#[test]
fn experiment_counts() {
    let r = experiment::run().unwrap();
    assert_eq!(r.scenario_count, 270);
    assert_eq!(r.run_count, 810);
    assert_eq!(r.summaries.len(), 9);
    assert!(
        r.summaries
            .iter()
            .filter(|s| s.algorithm == scheduler::Algorithm::CarbonAware)
            .all(|s| s.deadline_misses == 0)
    );
}
