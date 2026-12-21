"""Independent, standard-library-only cross-check of all archived experiment trials.

Run: python tests/verify_benchmark.py from any working directory.
This deliberately excludes unstable execution-time measurements.
"""
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/historical/neso-gb-2026-11.json"
SHA256 = "07f98ecadc72ce7aa27cce8182f1342482b29471042a87ce95b2d66fd83c5bc7"
MASK = (1 << 64) - 1

def load_profiles():
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == SHA256
    entries = json.loads(RAW.read_text())["data"]
    assert len(entries) == 1440
    first = datetime.fromisoformat("2026-11-01T00:00+00:00")
    profiles = defaultdict(list)
    for i, row in enumerate(entries):
        start = datetime.fromisoformat(row["from"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(row["to"].replace("Z", "+00:00"))
        assert start == first + timedelta(minutes=30*i) and end - start == timedelta(minutes=30)
        value = row["intensity"]["actual"]
        assert isinstance(value, int) and 0 <= value <= 5000
        profiles[row["from"][:10]].append(value)
    assert len(profiles) == 30 and all(len(v) == 48 for v in profiles.values())
    return profiles

def tasks(load, seed):
    def rnd(n):
        nonlocal seed
        seed = (seed * 6364136223846793005 + 1442695040888963407) & MASK
        return (seed >> 32) % n
    done, ts = 0, []
    while done < load:
        dur = 1 + rnd(min(4, load - done))
        done += dur
        ts.append((dur, done + rnd(49 - done), 50 + 25 * rnd(9)))
    for i in range(len(ts)-1, 0, -1):
        j = rnd(i+1)
        ts[i], ts[j] = ts[j], ts[i]
    return ts

def packed(ts, order):
    starts, curr = {}, 0
    for i in order:
        starts[i] = curr
        curr += ts[i][0]
    return starts

def score(t, start, values):
    length, _, w = t
    return w * sum(values[start:start+length])

def metrics(ts, positions, values):
    misses = sum(start + ts[i][0] > ts[i][1] for i, start in positions.items())
    return dict(emissions_g=sum(score(ts[i], v, values) for i, v in positions.items())/2000,
                energy_kwh=sum(t[0]*t[2] for t in ts)/2000,
                mean_wait_minutes=30*sum(positions.values())/len(ts),
                deadline_misses=misses,
                on_time_pct=(len(ts)-misses)*100/len(ts))

def carbon_aware(ts, edf, values, order):
    pos = edf.copy()
    for _ in range(5):
        change = False
        for i in order[::-1]:
            length, dl, _ = ts[i]
            old = pos[i]
            occupied = set().union(*(set(range(start, start+ts[j][0])) for j, start in pos.items() if j != i))
            candidates = [(score(ts[i], j, values), j) for j in range(dl-length+1)
                          if not occupied.intersection(range(j, j+length))]
            cost, start = min(candidates)
            if cost < score(ts[i], old, values):
                pos[i] = start
                change = True
        if not change:
            break
    return pos

def main():
    records = load_profiles()
    archive = json.loads((ROOT/"experiments/results.json").read_text())
    results = archive["trials"]
    expected = {(d,load,seed,alg) for d in records for load in (25,50,75)
                for seed in (101,202,303) for alg in ("fifo","edf","carbon_aware")}
    actual = {(r["date"],r["load_pct"],r["seed"],r["algorithm"]) for r in results}
    assert actual == expected and len(results) == len(expected) == 810
    assert archive["scenario_count"] == 270 and archive["run_count"] == 810
    groups = defaultdict(list)
    costs = {}
    for row in results:
        vals = records[row["date"]]
        ts = tasks(row["load_pct"]*48//100, row["seed"])
        order = sorted(range(len(ts)), key=lambda i: (ts[i][1], i))
        edf = packed(ts, order)
        assert all(edf[i]+ts[i][0] <= ts[i][1] for i in edf)
        pos = {"fifo": lambda: packed(ts, range(len(ts))), "edf": lambda: edf,
               "carbon_aware": lambda: carbon_aware(ts, edf, vals, order)}[row["algorithm"]]()
        obs = metrics(ts, pos, vals)
        groups[row["load_pct"], row["algorithm"]].append(obs)
        costs[row["date"], row["load_pct"], row["seed"], row["algorithm"]] = obs["emissions_g"]
        assert len(ts) == row["task_count"]
        for k, v in obs.items():
            assert math.isclose(v, row["metrics"][k], abs_tol=1e-8), (row, k, v)
        occupied = set().union(*(set(range(start,start+ts[i][0])) for i,start in pos.items()))
        assert len(occupied) == sum(t[0] for t in ts)
        assert all(0 <= s < 48 for s in occupied)
        if row["algorithm"] == "carbon_aware":
            assert obs["deadline_misses"] == 0
            assert obs["emissions_g"] <= metrics(ts, edf, vals)["emissions_g"]
    summaries = {(r["load_pct"],r["algorithm"]): r for r in archive["summaries"]}
    assert len(summaries) == len(archive["summaries"]) == len(groups) == 9
    totals = {}
    for key, rows in groups.items():
        summary = summaries[key]
        emissions = math.fsum(r["emissions_g"] for r in rows)
        totals[key] = emissions
        expected = {
            "trials": len(rows), "total_emissions_g": emissions,
            "total_energy_kwh": math.fsum(r["energy_kwh"] for r in rows),
            "deadline_misses": sum(r["deadline_misses"] for r in rows),
            "mean_wait_minutes": math.fsum(r["mean_wait_minutes"] for r in rows)/len(rows),
        }
        for field, value in expected.items():
            assert math.isclose(value, summary[field], rel_tol=1e-10, abs_tol=1e-8), (key,field)
    for (load, algorithm), total in totals.items():
        baseline = totals[load,"edf"]
        assert baseline > 0
        assert math.isclose((baseline-total)*100/baseline, summaries[load,algorithm]["reduction_vs_edf_pct"], abs_tol=1e-8)
    pairs = [(costs[d,load,seed,"edf"],costs[d,load,seed,"carbon_aware"])
             for d in records for load in (25,50,75) for seed in (101,202,303)]
    improved = sum(ca < edf-1e-8 for edf,ca in pairs)
    tied = sum(math.isclose(ca,edf,abs_tol=1e-8) for edf,ca in pairs)
    baseline = math.fsum(edf for edf,_ in pairs)
    proposed = math.fsum(ca for _,ca in pairs)
    print("PASS: 810/810 independent trial reproductions and 9/9 aggregate summaries.")
    print(f"EDF {baseline:.4f} g; CA {proposed:.4f} g; reduction {(baseline-proposed)*100/baseline:.6f}%; improved {improved}; tied {tied}.")

if __name__ == "__main__":
    main()
