"""Fixed day-ahead forecast experiment. Run with pinned dependencies, CPU only."""
from __future__ import annotations
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/forecast"
OUT = ROOT / "experiments/forecast/forecast_results.json"
UTC = dt.timezone.utc
FIRST = dt.datetime(2026, 1, 1, tzinfo=UTC)
VAL = dt.date(2026, 10, 1)
TEST = dt.date(2026, 11, 1)
END = dt.date(2026, 12, 12)
SLOT = dt.timedelta(minutes=30)
PARAMS = dict(max_iter=180, learning_rate=0.06, max_leaf_nodes=15,
              min_samples_leaf=25, l2_regularization=2.0,
              early_stopping=False, random_state=47)
METHODS = ("daily_naive", "weekly_naive", "ml")
FEATURES = ["horizon_slot","target_hour_sin","target_hour_cos","target_dow_sin",
            "target_dow_cos","target_month_sin","target_month_cos","daily_lag",
            "two_day_lag","weekly_lag","same_slot_previous_week_mean",
            "last_known_intensity","last_3h_mean","last_24h_mean","last_7d_mean",
            "last_24h_std","latest_change_from_day_ago"]

def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(UTC)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def load_history(data=DATA):
    raw_manifest=(data/"manifest.json").read_bytes()
    manifest=json.loads(raw_manifest)
    values=[]
    for chunk in manifest["chunks"]:
        if Path(chunk["file"]).name != chunk["file"]:
            raise ValueError("Invalid archive name")
        raw=gzip.decompress((data/chunk["file"]).read_bytes())
        if digest(raw)!=chunk["raw_sha256"]: raise ValueError("Raw data hash mismatch")
        rows=json.loads(raw)["data"]
        chunk_start=FIRST+len(values)*SLOT
        if (len(rows)!=chunk["records"] or parse_ts(chunk["start_utc"])!=chunk_start
            or parse_ts(chunk["end_exclusive_utc"])!=chunk_start+len(rows)*SLOT):
            raise ValueError("Chunk count or boundary mismatch")
        for row in rows:
            start=FIRST+len(values)*SLOT
            v=row["intensity"]["actual"]
            if (parse_ts(row["from"])!=start or parse_ts(row["to"])!=start+SLOT
                or type(v) is not int or not 0<=v<=5000):
                raise ValueError("Invalid observation or UTC chronology")
            values.append(v)
    expected=(END-FIRST.date()).days*48
    if len(values)!=expected or parse_ts(manifest["start_utc"])!=FIRST or parse_ts(manifest["end_exclusive_utc"])!=FIRST+expected*SLOT:
        raise ValueError(f"Expected {expected} chronological observations")
    return np.asarray(values,dtype=np.int64),digest(raw_manifest)

def day_index(day):
    return (day-FIRST.date()).days*48

def predict_inputs(values, day):
    """Features for a complete UTC day; history sliced BEFORE feature creation.
    Conservative 30-minute availability buffer: interval ending at origin is excluded.
    Historical archive does not prove the actual publication time of each estimate.
    """
    origin=day_index(day)
    history=np.asarray(values[:origin-1],dtype=float)
    if origin<8*48 or len(history)!=origin-1:
        raise ValueError("At least eight preceding days are required")
    latest=history[-1]
    tail=[latest, np.mean(history[-6:]), np.mean(history[-48:]),
          np.mean(history[-336:]), np.std(history[-48:]), latest-history[-49]]
    features=[]; daily=[]; weekly=[]
    for k in range(48):
        target=dt.datetime.combine(day,dt.time(),tzinfo=UTC)+k*SLOT
        idx=origin+k
        # Last slot yesterday is withheld by the availability buffer.
        # Use the same time two days earlier when yesterday's slot is not known.
        lag1=idx-48 if idx-48<len(history) else idx-96
        dv=history[lag1];wv=history[idx-336]
        prior=[history[idx-48*d] for d in range(1,8) if idx-48*d<len(history)]
        phase=2*math.pi*k/48
        dow=2*math.pi*target.weekday()/7
        month=2*math.pi*(target.month-1)/12
        features.append([k,math.sin(phase),math.cos(phase),math.sin(dow),math.cos(dow),
                         math.sin(month),math.cos(month),dv,history[idx-96],wv,np.mean(prior),*tail])
        daily.append(int(dv));weekly.append(int(wv))
    return np.asarray(features),daily,weekly

def dates(start,end):
    return [start+dt.timedelta(days=i) for i in range((end-start).days)]

def training(values, end):
    xs=[];ys=[]
    for day in dates(FIRST.date()+dt.timedelta(days=8),end):
        x,_,_=predict_inputs(values,day)
        i=day_index(day)
        xs.append(x);ys.append(values[i:i+48])
    return np.vstack(xs),np.concatenate(ys)

def fit(values,end):
    x,y=training(values,end)
    model=HistGradientBoostingRegressor(**PARAMS)
    with threadpool_limits(limits=1):
        model.fit(x,y)
    return model,len(y)

def evaluate(values,model,start,end):
    records=[]
    for day in dates(start,end):
        x,daily,weekly=predict_inputs(values,day)
        with threadpool_limits(limits=1):
            forecast=np.rint(np.clip(model.predict(x),0,5000)).astype(int).tolist()
        i=day_index(day)
        actual=values[i:i+48].tolist()
        records.append({"date":day.isoformat(),"actual":actual,"daily_naive":daily,
                        "weekly_naive":weekly,"ml":forecast})
    return records

def metrics(records):
    result={}
    a=np.asarray([r["actual"] for r in records],dtype=float)
    for name in METHODS:
        p=np.asarray([r[name] for r in records],dtype=float)
        errors=p-a
        result[name]={"mae":float(np.mean(abs(errors))),"rmse":float(np.sqrt(np.mean(errors**2))),
                      "mae_0_6h":float(np.mean(abs(errors[:,:12]))),
                      "mae_6_12h":float(np.mean(abs(errors[:,12:24]))),
                      "mae_12_18h":float(np.mean(abs(errors[:,24:36]))),
                      "mae_18_24h":float(np.mean(abs(errors[:,36:]))),
                      "observations":int(a.size)}
    return result

def main(out=OUT):
    values,sha=load_history()
    model,n=fit(values,VAL)
    val=evaluate(values,model,VAL,TEST)
    # Hyperparameters and features are fixed, not selected using the test period.
    model,final_n=fit(values,TEST)
    test=evaluate(values,model,TEST,END)
    report={"schema_version":1,"model":"HistGradientBoostingRegressor","model_params":PARAMS,
            "versions":{"python":__import__("platform").python_version(),"numpy":np.__version__,"scikit_learn":sklearn.__version__},
            "data_manifest_sha256":sha,"data_observations":int(len(values)),
            "source":"NESO Carbon Intensity API (Great Britain national), CC BY 4.0",
            "description":"Retrospective daily forecast replay, not a live/as-issued forecast. Past archived actual estimates only; 30-minute availability buffer; no future actuals in features.",
            "feature_names":FEATURES,"splits":{"warmup_days":8,"train_start":"2026-01-09","initial_train_end_exclusive":str(VAL),
            "validation_start":str(VAL),"validation_end_exclusive":str(TEST),"final_train_end_exclusive":str(TEST),
            "test_start":str(TEST),"test_end_exclusive":str(END),"initial_training_rows":n,"final_training_rows":final_n},
            "validation_metrics":metrics(val),"test_metrics":metrics(test),"validation_days":val,"test_days":test}
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"data_observations":report["data_observations"],"splits":report["splits"],"validation":report["validation_metrics"],"test":report["test_metrics"]},indent=2))
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT)
    main(parser.parse_args().out)
