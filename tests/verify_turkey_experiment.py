"""Independent audit of licensed local Turkey observations and forecast-policy replay.

No model training/import from the production collector. Run only after local fetch,
training and Rust benchmark. Output is an aggregate audit, not redistributed data.
"""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from verify_benchmark import tasks, packed, carbon_aware, metrics

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/private/turkey"
RESULTS=ROOT/"experiments/private"
HOUR=dt.timedelta(hours=1)
METHODS=("daily_naive","weekly_naive","ml")
POLICIES=("fifo","edf","ca_daily_naive","ca_weekly_naive","ca_ml","ca_oracle")

def close(a,b):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8),(a,b)

def stamp(s):
    t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    assert t.tzinfo is not None
    return t.astimezone(dt.timezone.utc)

def audit():
    raw=(DATA/"manifest.json").read_bytes();m=json.loads(raw)
    first=stamp(m["start_utc"]);end=stamp(m["end_exclusive_utc"])
    vals=[]
    for c in m["chunks"]:
        assert Path(c["file"]).name==c["file"]
        b=(DATA/c["file"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==c["sha256"]
        payload=json.loads(b)
        assert (payload["zone"],payload["unit"],payload["temporalGranularity"],
                payload["emissionFactorType"],payload["flowTraced"],payload["resamplingMethod"])==("TR","gCO₂eq/kWh","hourly","direct",True,"NONE")
        assert stamp(c["start_utc"])==first+len(vals)*HOUR
        rows=sorted(payload["data"],key=lambda x:stamp(x["datetime"]))
        assert len(rows)==c["records"]
        for row in rows:
            assert stamp(row["datetime"])==first+len(vals)*HOUR
            v=row["value"]
            assert type(v) in (int,float) and math.isfinite(v) and 0<=v<=5000
            vals.append(math.floor(v+.5))
        assert stamp(c["end_exclusive_utc"])==first+len(vals)*HOUR
    assert first+len(vals)*HOUR==end
    report=json.loads((RESULTS/"turkey_forecast.json").read_text())
    sched=json.loads((RESULTS/"turkey_scheduling.json").read_text())
    assert report["data_manifest_sha256"]==sched["data_manifest_sha256"]==hashlib.sha256(raw).hexdigest()
    assert (report["region"],report["data_resolution_minutes"],report["unit"],report["data_observations"])==("TR",60,"gCO₂eq/kWh",len(vals))
    splits=report["splits"]
    validation=dt.date.fromisoformat(splits["validation_start"])
    test=dt.date.fromisoformat(splits["test_start"])
    assert splits["initial_train_end_exclusive"]==str(validation) and splits["final_train_end_exclusive"]==str(test)
    assert splits["initial_training_rows"]==(validation-first.date()).days*24-8*24
    assert splits["final_training_rows"]==(test-first.date()).days*24-8*24
    for period,start,stop in [("validation",validation,test),("test",test,end.date())]:
        days=report[period+"_days"]
        assert len(days)==(stop-start).days
        for i,row in enumerate(days):
            day=start+dt.timedelta(days=i)
            assert row["date"]==str(day)
            j=(day-first.date()).days*24
            for k in ("actual",*METHODS):
                v=row[k]
                assert len(v)==48 and all(type(x) is int and 0<=x<=5000 for x in v)
                assert v[::2]==v[1::2]
            assert row["actual"][::2]==vals[j:j+24]
            assert row["daily_naive"][::2]==vals[j-24:j-1]+[vals[j-25]]
            assert row["weekly_naive"][::2]==vals[j-168:j-144]
        for method in METHODS:
            errors=[r[method][k]-r["actual"][k] for r in days for k in range(0,48,2)]
            actual=report[period+"_metrics"][method]
            assert actual["observations"]==len(errors)
            close(actual["mae"],sum(abs(e) for e in errors)/len(errors))
            close(actual["rmse"],math.sqrt(sum(e*e for e in errors)/len(errors)))
            for h in range(0,24,6):
                e=[abs(r[method][k]-r["actual"][k]) for r in days for k in range(2*h,2*(h+6),2)]
                close(actual[f"mae_{h}_{h+6}h"],sum(e)/len(e))
    records={d["date"]:d for d in report["test_days"]}
    expected={(d,l,s,p) for d in records for l in (25,50,75) for s in (101,202,303) for p in POLICIES}
    trials=sched["trials"]
    assert {(r["date"],r["load_pct"],r["seed"],r["policy"]) for r in trials}==expected and len(trials)==len(expected)
    assert sched["scenario_count"]==len(records)*9 and sched["run_count"]==len(expected)
    checks={}
    for r in trials:
        day=records[r["date"]];ts=tasks(r["load_pct"]*48//100,r["seed"])
        order=sorted(range(len(ts)),key=lambda i:(ts[i][1],i));edf=packed(ts,order)
        methods=dict(ca_daily_naive="daily_naive",ca_weekly_naive="weekly_naive",ca_ml="ml",ca_oracle="actual")
        pos=packed(ts,range(len(ts))) if r["policy"]=="fifo" else edf if r["policy"]=="edf" else carbon_aware(ts,edf,day[methods[r["policy"]]],order)
        assert r["starts"]==[pos[i] for i in range(len(ts))] and r["task_count"]==len(ts)
        score=metrics(ts,pos,day["actual"])
        for k,v in r["metrics"].items():close(v,score[k])
        if r["policy"]!="fifo":assert score["deadline_misses"]==0
        checks[r["date"],r["load_pct"],r["seed"],r["policy"]]=score
    summaries={(s["period"],s["load_pct"],s["policy"]):s for s in sched["summaries"]}
    assert len(summaries)==len(sched["summaries"])
    periods=["all"]+[name for name,prefix in [("november","2026-11"),("december","2026-12")] if any(d.startswith(prefix) for d in records)]
    assert set(summaries)=={(period,load,policy) for period in periods for load in (None,25,50,75) for policy in POLICIES}
    for (period,load,policy),s in summaries.items():
        keep=lambda k:(period=="all" or (period=="november" and k[0].startswith("2026-11")) or (period=="december" and k[0].startswith("2026-12"))) and (load is None or load==k[1])
        keys=[k for k in checks if keep(k) and k[3]==policy]
        a=[checks[k] for k in keys];b=[checks[k[:3]+("edf",)] for k in keys]
        n=len(a);total=math.fsum(r["emissions_g"] for r in a);base=math.fsum(r["emissions_g"] for r in b)
        diffs=[x["emissions_g"]-y["emissions_g"] for x,y in zip(a,b)]
        expected=dict(trials=n,total_emissions_g=total,total_energy_kwh=math.fsum(r["energy_kwh"] for r in a),
                      mean_wait_minutes=math.fsum(r["mean_wait_minutes"] for r in a)/n,deadline_misses=sum(r["deadline_misses"] for r in a),
                      improved=sum(d< -1e-8 for d in diffs),tied=sum(abs(d)<1e-8 for d in diffs),worsened=sum(d>1e-8 for d in diffs))
        for k,v in expected.items():close(s[k],v)
        if base:close(s["reduction_vs_edf_pct"],100*(base-total)/base)
        else:assert s["reduction_vs_edf_pct"] is None
    print(f"PASS: {len(vals)} hourly actual estimates; forecast accuracy, {len(trials)} independent placements/scores and {len(summaries)} summaries.")
if __name__=="__main__":
    audit()
