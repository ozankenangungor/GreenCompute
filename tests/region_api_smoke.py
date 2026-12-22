"""Run against freshly started loopback server WITHOUT academic API key."""
import json
import sys
import urllib.request
import urllib.error
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:3000"
def api(path,body=None):
    req=urllib.request.Request(base+"/api"+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=15) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as e:return e.code,json.load(e)
s,r=api("/regions");assert s==200
assert r==[dict(id="GB",name="Great Britain",provider="NESO",configured=True),dict(id="TR",name="Türkiye",provider="Electricity Maps",configured=False)]
s,p=api("/regions/GB/historical/2026-11-15")
assert s==200 and p["region"]=="GB" and p["unit"]=="gCO₂/kWh" and len(p["intensities"])==48
for path in ("/regions/TR/historical/2026-11-15","/regions/TR/forecast","/regions/TR/ml-forecast"):
    s,b=api(path);assert s==503 and "Türkiye" in b["error"],(path,s,b)
assert api("/regions/GB/historical/2026-10-15")[0]==404
assert api("/regions/XX/forecast")[0]==400
assert api("/regions/TR/historical/not-a-day")[0]==400
# Synthetic unit test fixture to validate scheduling and metadata only, never provider data.
tr=dict(p,region="TR",unit="gCO₂eq/kWh",data_resolution_minutes=60,source="SYNTHETIC TEST ONLY",intensities=[300]*48)
task=dict(id="test",name="test",duration_slots=2,deadline_slot=48,power_w=100)
s,r=api("/compare",dict(tasks=[task],profile=tr))
assert s==200 and r["profile"]["region"]=="TR"
assert r["comparison"]["plans"][2]["metrics"]["emissions_g"]==30
tr["intensities"][1]=301
assert api("/compare",dict(tasks=[task],profile=tr))[0]==400
tr["intensities"][1]=300;tr["unit"]="gCO₂/kWh"
assert api("/compare",dict(tasks=[task],profile=tr))[0]==400
print("PASS: GB archival profile, honest unconfigured TR response, no fallback, region/unit validation and synthetic scheduler adapter.")
