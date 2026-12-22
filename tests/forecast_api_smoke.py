"""Verify archive API and schedule integration using a disposable local server."""
import json,sys,urllib.request
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:3000"
def api(path,data=None):
    body=None if data is None else json.dumps(data).encode()
    with urllib.request.urlopen(urllib.request.Request(base+"/api"+path,data=body,headers={"Content-Type":"application/json"}),timeout=15) as res:
        return json.load(res)
report=api("/ml-forecast")
assert len(report["test_days"])==41 and report["scheduling"]["scenario_count"]==369 and report["scheduling"]["run_count"]==2214
assert "trials" not in report["scheduling"] and "validation_days" not in report
day=report["test_days"][0]
profile={"region":"GB","unit":"gCO₂/kWh","data_resolution_minutes":30,"label":"Smoke ML profile","start_utc":day["date"]+"T00:00:00+00:00","kind":"archived_ml_forecast","source":"GP1 archived forecast","intensities":day["ml"],"retrieved_at":None}
task={"id":"smoke","name":"Deferred batch","duration_slots":2,"deadline_slot":48,"power_w":100}
r=api("/compare",{"tasks":[task],"profile":profile})
assert r["profile"]==profile and len(r["comparison"]["plans"])==3
ca=r["comparison"]["plans"][2]
place=ca["placements"][0]
assert ca["metrics"]["deadline_misses"]==0
assert ca["metrics"]["emissions_g"]==100*sum(day["ml"][place["start_slot"]:place["end_slot"]])/2000
assert len(api("/profiles"))==30 and api("/health")["status"]=="ok"
print("PASS: ML forecast API, archive schema, profile integration, correct forecast-scored task, historical profile isolation and health.")
