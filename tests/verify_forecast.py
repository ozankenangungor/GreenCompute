"""Independent standard-library audit of forecast inputs, metrics and schedules.
Does not train the model; tests/test_forecast_model.py tests feature construction.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from verify_benchmark import tasks,packed,carbon_aware,metrics

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/forecast"
RESULTS=ROOT/"experiments/forecast"
FIRST=dt.datetime(2026,1,1,tzinfo=dt.timezone.utc)
SLOT=dt.timedelta(minutes=30)
METHODS=("daily_naive","weekly_naive","ml")
POLICIES=("fifo","edf","ca_daily_naive","ca_weekly_naive","ca_ml","ca_oracle")
def close(a,b): assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8),(a,b)
def stamp(s):return dt.datetime.fromisoformat(s.replace("Z","+00:00"))
def load():
    raw_manifest=(DATA/"manifest.json").read_bytes()
    manifest=json.loads(raw_manifest)
    values=[]
    for c in manifest["chunks"]:
        raw=gzip.decompress((DATA/c["file"]).read_bytes())
        assert hashlib.sha256(raw).hexdigest()==c["raw_sha256"]
        rows=json.loads(raw)["data"]
        assert len(rows)==c["records"]
        assert stamp(c["start_utc"])==FIRST+len(values)*SLOT
        for row in rows:
            assert stamp(row["from"])==FIRST+len(values)*SLOT
            assert stamp(row["to"])==FIRST+(len(values)+1)*SLOT
            v=row["intensity"]["actual"]
            assert type(v) is int and 0<=v<=5000
            values.append(v)
        assert stamp(c["end_exclusive_utc"])==FIRST+len(values)*SLOT
    assert len(values)==16560
    return values,hashlib.sha256(raw_manifest).hexdigest()
def check_forecasts(report,values):
    starts={"validation":dt.date(2026,10,1),"test":dt.date(2026,11,1)}
    ends={"validation":dt.date(2026,11,1),"test":dt.date(2026,12,12)}
    assert report["data_observations"]==len(values)
    assert report["splits"]["initial_training_rows"]==12720 and report["splits"]["final_training_rows"]==14208
    assert report["splits"]["initial_train_end_exclusive"]=="2026-10-01"
    assert report["splits"]["final_train_end_exclusive"]=="2026-11-01"
    for split in starts:
        rows=report[split+"_days"]
        assert len(rows)==(ends[split]-starts[split]).days
        for i,r in enumerate(rows):
            day=starts[split]+dt.timedelta(days=i);idx=(day-FIRST.date()).days*48
            assert r["date"]==str(day)
            assert r["actual"]==values[idx:idx+48]
            assert r["daily_naive"]==values[idx-48:idx-1]+[values[idx-49]]
            assert r["weekly_naive"]==values[idx-336:idx-288]
            for name in METHODS:assert len(r[name])==48 and all(type(v) is int and 0<=v<=5000 for v in r[name])
        for name in METHODS:
            e=[r[name][i]-r["actual"][i] for r in rows for i in range(48)]
            obs=report[split+"_metrics"][name]
            close(obs["mae"],sum(abs(v) for v in e)/len(e));close(obs["rmse"],math.sqrt(sum(v*v for v in e)/len(e)))
            assert obs["observations"]==len(e)
            for offset,field in [(0,"mae_0_6h"),(12,"mae_6_12h"),(24,"mae_12_18h"),(36,"mae_18_24h")]:
                errors=[abs(r[name][i]-r["actual"][i]) for r in rows for i in range(offset,offset+12)]
                close(obs[field],sum(errors)/len(errors))
    print("PASS: 16,560 raw observation hashes/chronology; 72 forecast days; all naive forecasts and forecast metrics independently verified.")

def check_schedules(report,scheduled):
    records={d["date"]:d for d in report["test_days"]}
    expected={(d,l,s,p) for d in records for l in (25,50,75) for s in (101,202,303) for p in POLICIES}
    rows=scheduled["trials"]
    assert scheduled["data_manifest_sha256"]==report["data_manifest_sha256"]
    actual={(r["date"],r["load_pct"],r["seed"],r["policy"]) for r in rows}
    assert actual==expected and len(actual)==len(rows)==2214
    assert scheduled["scenario_count"]==369 and scheduled["run_count"]==2214
    checks={}
    for r in rows:
        day=records[r["date"]];ts=tasks(r["load_pct"]*48//100,r["seed"])
        order=sorted(range(len(ts)),key=lambda i:(ts[i][1],i));edf=packed(ts,order)
        source={"ca_daily_naive":"daily_naive","ca_weekly_naive":"weekly_naive","ca_ml":"ml","ca_oracle":"actual"}
        pos=packed(ts,range(len(ts))) if r["policy"]=="fifo" else edf if r["policy"]=="edf" else carbon_aware(ts,edf,day[source[r["policy"]]],order)
        assert r["starts"]==[pos[i] for i in range(len(ts))] and r["task_count"]==len(ts)
        occupied=set().union(*(set(range(start,start+ts[i][0])) for i,start in pos.items()))
        assert len(occupied)==sum(t[0] for t in ts) and all(0<=i<48 for i in occupied)
        score=metrics(ts,pos,day["actual"])
        for field in r["metrics"]:close(r["metrics"][field],score[field])
        if r["policy"]!="fifo":assert score["deadline_misses"]==0
        checks[r["date"],r["load_pct"],r["seed"],r["policy"]]=score
    summaries={(s["period"],s["load_pct"],s["policy"]):s for s in scheduled["summaries"]}
    assert len(summaries)==len(scheduled["summaries"])==72
    for (period,load,policy),s in summaries.items():
        keep=lambda k:(period=="all" or (period=="november" and k[0].startswith("2026-11")) or (period=="december" and k[0].startswith("2026-12"))) and (load is None or k[1]==load)
        keys=[k for k in checks if keep(k) and k[3]==policy];a=[checks[k] for k in keys];b=[checks[k[:3]+("edf",)] for k in keys]
        n=len(a);total=math.fsum(x["emissions_g"] for x in a);base=math.fsum(x["emissions_g"] for x in b)
        diffs=[x["emissions_g"]-y["emissions_g"] for x,y in zip(a,b)]
        result={"trials":n,"total_emissions_g":total,"total_energy_kwh":math.fsum(x["energy_kwh"] for x in a),
                "mean_wait_minutes":math.fsum(x["mean_wait_minutes"] for x in a)/n,
                "deadline_misses":sum(x["deadline_misses"] for x in a),
                "reduction_vs_edf_pct":100*(base-total)/base,"improved":sum(d< -1e-8 for d in diffs),
                "tied":sum(abs(d)<1e-8 for d in diffs),"worsened":sum(d>1e-8 for d in diffs)}
        for field,v in result.items():close(s[field],v)
    print("PASS: 2,214/2,214 policy runs, exact independently reconstructed placements, post-hoc metrics and 72/72 summaries.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--forecast-only",action="store_true");p.add_argument("--scheduling",type=Path,default=RESULTS/"scheduling_results.json");a=p.parse_args()
    data,sha=load();report=json.loads((RESULTS/"forecast_results.json").read_text());assert report["data_manifest_sha256"]==sha
    check_forecasts(report,data)
    if not a.forecast_only:check_schedules(report,json.loads(a.scheduling.read_text()))
