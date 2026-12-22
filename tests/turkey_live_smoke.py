"""Explicit acceptance gate. Run against local backend with approved academic API access.
Does not download/archive or print licensed carbon values; no invented values.
"""
import argparse
import datetime as dt
import json
import urllib.error
import urllib.request

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--url",default="http://127.0.0.1:3000")
parser.add_argument("--date",default="2026-11-15",type=dt.date.fromisoformat)
parser.add_argument("--require-forecast",action="store_true")
args=parser.parse_args()

def get(path,body=None):
    request=urllib.request.Request(args.url+"/api"+path,
        data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=25) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as e:return e.code,json.load(e)

def validate(p,kind):
    assert p["region"]=="TR" and p["unit"]=="gCO₂eq/kWh" and p["data_resolution_minutes"]==60
    assert p["kind"]==kind and "Electricity Maps" in p["source"]
    v=p["intensities"]
    assert len(v)==48 and v[::2]==v[1::2] and all(type(x) is int and 0<=x<=5000 for x in v)
    task=dict(id="smoke",name="Deferred computing",duration_slots=2,deadline_slot=48,power_w=150)
    status,r=get("/compare",dict(profile=p,tasks=[task]))
    assert status==200 and r["comparison"]["plans"][2]["metrics"]["deadline_misses"]==0

status,regions=get("/regions")
assert status==200 and next(x for x in regions if x["id"]=="TR")["configured"],"Academic key is not configured"
status,history=get("/regions/TR/historical/"+str(args.date))
if status!=200:raise SystemExit(f"Historical acceptance failed: HTTP {status}; {history.get('error','')}")
validate(history,"historical_actual_estimate")
assert history["start_utc"].startswith(str(args.date)+"T00:00")
print("PASS Türkiye: authenticated historical request, 24 hourly values, correct metadata and scheduler integration.")
status,forecast=get("/regions/TR/forecast")
if status==200:
    validate(forecast,"forecast")
    start=dt.datetime.fromisoformat(forecast["start_utc"])
    assert start>=dt.datetime.now(dt.timezone.utc) and start.minute==0
    print("PASS Türkiye: authenticated complete future forecast and scheduler integration.")
else:
    print(f"Türkiye live forecast unavailable: HTTP {status}; {forecast.get('error','')}. Historical support remains verified.")
    if args.require_forecast:raise SystemExit(1)
