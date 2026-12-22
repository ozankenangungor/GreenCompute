"""Optional private Türkiye experiment using hourly Electricity Maps v5 direct CO2eq.

Commands: fetch (requires academic API key); train (local archived observations).
The downloaded data and results must stay in gitignored private directories.
No synthetic data is used as an experimental finding.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/private/turkey"
OUT = ROOT / "experiments/private/turkey_forecast.json"
UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
DAY = dt.timedelta(days=1)
SOURCE = "Electricity Maps Türkiye (TR), hourly direct consumption-based gCO₂eq/kWh"
URL = "https://api.electricitymaps.com/v5/carbon-intensity/actuals/range"
PARAMS = dict(max_iter=180, learning_rate=.06, max_leaf_nodes=15,
              min_samples_leaf=25, l2_regularization=2., early_stopping=False, random_state=47)
METHODS = ("daily_naive", "weekly_naive", "ml")

def utc(day):
    return dt.datetime.combine(day, dt.time(), tzinfo=UTC)

def parse_ts(value):
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone missing")
    return parsed.astimezone(UTC)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def parse_chunk(raw, start, end):
    payload = json.loads(raw)
    wanted = {"zone":"TR","unit":"gCO₂eq/kWh","flowTraced":True,
              "emissionFactorType":"direct","temporalGranularity":"hourly",
              "resamplingMethod":"NONE"}
    if any(payload.get(k) != v for k,v in wanted.items()):
        raise ValueError("Unexpected zone, unit, basis or resolution")
    points = {}
    for row in payload["data"]:
        stamp = parse_ts(row["datetime"])
        value = row["value"]
        if (not start <= stamp < end or stamp.minute or stamp.second or stamp.microsecond
            or stamp in points or isinstance(value,bool) or not isinstance(value,(int,float))
            or not math.isfinite(value) or not 0 <= value <= 5000):
            raise ValueError("Missing, duplicate, misaligned or invalid hourly observation")
        # Positive values: same nearest-integer half-up rule as Rust.
        points[stamp] = math.floor(value+.5)
    expected = int((end-start).total_seconds()//3600)
    if len(points) != expected:
        raise ValueError(f"Expected {expected} hourly values, found {len(points)}")
    return [points[start+i*HOUR] for i in range(expected)]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        return None

def save_private(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Fail instead of overwriting existing evidence or following existing symlinks.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw)

def fetch(start_day, end_day):
    if not start_day < end_day <= dt.datetime.now(UTC).date():
        raise ValueError("Choose a nonempty range of fully elapsed UTC days")
    token = os.environ.get("ELECTRICITY_MAPS_API_KEY","").strip()
    if not token:
        raise ValueError("Set ELECTRICITY_MAPS_API_KEY in your local environment first")
    if DATA.exists():
        raise ValueError(f"{DATA} already exists. Preserve it; move to a separate private backup before a new fetch.")
    DATA.mkdir(parents=True,mode=0o700)
    opener = urllib.request.build_opener(NoRedirect)
    start, end = utc(start_day), utc(end_day)
    manifest = {"schema_version":1,"source":SOURCE,"start_utc":start.isoformat(),
                "end_exclusive_utc":end.isoformat(),"resolution_minutes":60,
                "chunks":[]}
    cursor = start
    while cursor < end:
        stop=min(cursor+7*DAY,end)
        query=urllib.parse.urlencode(dict(zone="TR",temporalGranularity="hourly",resamplingMethod="NONE",
                              emissionFactorType="direct",flowTraced="true",
                              start=cursor.isoformat(),end=(stop-HOUR).isoformat()))
        req=urllib.request.Request(URL+"?"+query,headers={"auth-token":token,"Accept":"application/json"})
        try:
            with opener.open(req,timeout=30) as r:
                raw=r.read(2_000_001)
                if len(raw)>2_000_000:
                    raise ValueError("Provider response too large")
        except urllib.error.HTTPError as e:
            raise ValueError(f"Electricity Maps HTTP {e.code}; no data were substituted") from None
        except urllib.error.URLError:
            raise ValueError("Electricity Maps connection failed; no data were substituted") from None
        vals=parse_chunk(raw,cursor,stop)
        name=cursor.strftime("%Y%m%d")+".json"
        save_private(DATA/name,raw)
        manifest["chunks"].append({"file":name,"url":URL+"?"+query,"sha256":sha(raw),
                                    "start_utc":cursor.isoformat(),"end_exclusive_utc":stop.isoformat(),
                                    "retrieved_at":dt.datetime.now(UTC).isoformat(),"records":len(vals)})
        print(f"Verified {len(vals)} hourly records through {(stop-DAY).date()}",flush=True)
        cursor=stop
    save_private(DATA/"manifest.json",(json.dumps(manifest,indent=2)+"\n").encode())
    print(f"Verified archive: {sum(c['records'] for c in manifest['chunks'])} hourly values; private data only.")

def load_history():
    raw=(DATA/"manifest.json").read_bytes()
    m=json.loads(raw)
    if (m["schema_version"],m["source"],m["resolution_minutes"])!=(1,SOURCE,60):
        raise ValueError("Incorrect archive metadata")
    first, end = parse_ts(m["start_utc"]), parse_ts(m["end_exclusive_utc"])
    cursor=first
    vals=[]
    for c in m["chunks"]:
        path=Path(c["file"])
        if path.name!=c["file"]:
            raise ValueError("Invalid archive path")
        b=(DATA/path).read_bytes()
        stop=parse_ts(c["end_exclusive_utc"])
        if sha(b)!=c["sha256"] or parse_ts(c["start_utc"])!=cursor or stop<=cursor or stop>end:
            raise ValueError("Invalid archive chronology/hash")
        chunk=parse_chunk(b,cursor,stop)
        if len(chunk)!=c["records"]:
            raise ValueError("Archive record count mismatch")
        vals.extend(chunk)
        cursor=stop
    if cursor!=end or len(vals)!=int((end-first).total_seconds()//3600):
        raise ValueError("Archive is incomplete")
    return first.date(),end.date(),vals,sha(raw)

def dates(start,end):
    return (start+i*DAY for i in range((end-start).days))

def features(values, first, day):
    """Native hourly features; withhold the entire hour ending at midnight."""
    import numpy as np
    origin=(day-first).days*24
    if origin<8*24 or origin>len(values):
        raise ValueError("At least eight complete preceding days are required")
    hist=np.asarray(values[:origin-1],dtype=float)
    latest=hist[-1]
    tail=[latest,np.mean(hist[-3:]),np.mean(hist[-24:]),np.mean(hist[-168:]),
          np.std(hist[-24:]),latest-hist[-25]]
    x=[]; daily=[]; weekly=[]
    for h in range(24):
        i=origin+h
        lag1=i-24 if i-24<len(hist) else i-48
        v,w=hist[lag1],hist[i-168]
        prior=[hist[i-24*d] for d in range(1,8) if i-24*d<len(hist)]
        phase=2*math.pi*h/24
        dow=2*math.pi*day.weekday()/7
        mon=2*math.pi*(day.month-1)/12
        x.append([h,math.sin(phase),math.cos(phase),math.sin(dow),math.cos(dow),
                  math.sin(mon),math.cos(mon),v,hist[i-48],w,np.mean(prior),*tail])
        daily.append(int(v));weekly.append(int(w))
    return np.asarray(x),daily,weekly

def fit(values,first,stop):
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingRegressor
    from threadpoolctl import threadpool_limits
    xs=[];ys=[]
    for day in dates(first+8*DAY,stop):
        i=(day-first).days*24
        xs.append(features(values,first,day)[0])
        ys.extend(values[i:i+24])
    with threadpool_limits(limits=1):
        model=HistGradientBoostingRegressor(**PARAMS).fit(np.vstack(xs),np.asarray(ys))
    return model,len(ys)

def evaluate(values,first,model,start,end):
    import numpy as np
    rows=[]
    for day in dates(start,end):
        x,d,w=features(values,first,day)
        i=(day-first).days*24
        p=np.rint(np.clip(model.predict(x),0,5000)).astype(int).tolist()
        rows.append(dict(date=str(day),actual=values[i:i+24],daily_naive=d,weekly_naive=w,ml=p))
    return rows

def metrics(rows):
    import numpy as np
    a=np.asarray([r["actual"] for r in rows],dtype=float)
    out={}
    for m in METHODS:
        err=np.asarray([r[m] for r in rows],dtype=float)-a
        out[m]=dict(mae=float(np.mean(abs(err))),rmse=float(np.sqrt(np.mean(err**2))),
                    observations=int(a.size))
        for start in (0,6,12,18):
            out[m][f"mae_{start}_{start+6}h"]=float(np.mean(abs(err[:,start:start+6])))
    return out

def expand(rows):
    return [{k: v if k=="date" else [x for n in v for x in (n,n)] for k,v in r.items()} for r in rows]

def train(val,test):
    import platform
    import sklearn
    import numpy as np
    first,end,values,manifest_sha=load_history()
    # Deliberately require substantive chronological splits, not a toy few-day demonstration.
    if not first+dt.timedelta(days=38)<=val<=test-7*DAY or not test<=end-7*DAY:
        raise ValueError("Need 8 warm-up, at least 30 train, 7 validation and 7 test days")
    model,n=fit(values,first,val)
    validation=evaluate(values,first,model,val,test)
    model,final_n=fit(values,first,test)
    held=evaluate(values,first,model,test,end)
    report=dict(schema_version=1,region="TR",unit="gCO₂eq/kWh",data_resolution_minutes=60,
        model="HistGradientBoostingRegressor",model_params=PARAMS,
        source=SOURCE,data_manifest_sha256=manifest_sha,data_observations=len(values),
        description="Private retrospective hourly forecast replay, not live. One-hour availability buffer; hold each hourly predicted and actual value over two scheduler slots. Historical estimates can be revised.",
        versions=dict(python=platform.python_version(),numpy=np.__version__,scikit_learn=sklearn.__version__),
        splits=dict(train_start=str(first+8*DAY),initial_train_end_exclusive=str(val),validation_start=str(val),
                    validation_end_exclusive=str(test),final_train_end_exclusive=str(test),test_start=str(test),
                    test_end_exclusive=str(end),initial_training_rows=n,final_training_rows=final_n),
        validation_metrics=metrics(validation),test_metrics=metrics(held),
        validation_days=expand(validation),test_days=expand(held))
    save_private(OUT,(json.dumps(report,indent=2)+"\n").encode())
    print(json.dumps({"hourly_observations":len(values),"splits":report["splits"],"test_metrics":report["test_metrics"]},indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    f=sub.add_parser("fetch");f.add_argument("--start",type=dt.date.fromisoformat,default=dt.date(2026,1,1));f.add_argument("--end-exclusive",type=dt.date.fromisoformat,default=dt.date(2026,12,12))
    t=sub.add_parser("train");t.add_argument("--validation-start",type=dt.date.fromisoformat,default=dt.date(2026,10,1));t.add_argument("--test-start",type=dt.date.fromisoformat,default=dt.date(2026,11,1))
    args=parser.parse_args()
    try:
        if args.action=="fetch":fetch(args.start,args.end_exclusive)
        else:train(args.validation_start,args.test_start)
    except (ValueError,KeyError,OSError) as e:
        parser.exit(1,f"Stopped: {e}\n")
