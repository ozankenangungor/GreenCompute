"""Fetch contiguous GB national historical estimates, with exact raw provenance."""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
SLOT = dt.timedelta(minutes=30)
BASE = "https://api.carbonintensity.org.uk/intensity/"
START = dt.date(2026, 1, 1)
END_EXCLUSIVE = dt.date(2026, 12, 12)

def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%MZ")

def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(UTC)

def fetch(out):
    out.mkdir(parents=True, exist_ok=True)
    chunks=[]
    start=dt.datetime.combine(START,dt.time(),tzinfo=UTC)
    end=dt.datetime.combine(END_EXCLUSIVE,dt.time(),tzinfo=UTC)
    while start<end:
        stop=min(start+dt.timedelta(days=30),end)
        url=BASE+stamp(start+SLOT)+"/"+stamp(stop)
        path=out/(start.strftime("%Y%m%d")+"-"+stop.strftime("%Y%m%d")+".json.gz")
        if path.exists():
            raw=gzip.decompress(path.read_bytes())
        else:
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"GreenCompute-GP1/1.0"}),timeout=45) as res:
                        raw=res.read()
                    break
                except Exception:
                    if attempt==2: raise
                    time.sleep(2**attempt)
        rows=json.loads(raw)["data"]
        expected=int((stop-start)/SLOT)
        if len(rows)!=expected: raise ValueError(f"{url}: expected {expected}, found {len(rows)}")
        for i,row in enumerate(rows):
            a=parse_ts(row["from"]);b=parse_ts(row["to"]);v=row["intensity"]["actual"]
            if a!=start+i*SLOT or b!=a+SLOT or type(v) is not int or not 0<=v<=5000:
                raise ValueError(f"{url}: invalid slot {i}")
        if not path.exists(): path.write_bytes(gzip.compress(raw,mtime=0))
        chunks.append({"file":path.name,"url":url,"start_utc":stamp(start),"end_exclusive_utc":stamp(stop),"records":expected,"raw_sha256":hashlib.sha256(raw).hexdigest()})
        print(path.name, expected, flush=True)
        start=stop
    manifest={"source":"NESO Carbon Intensity API, Great Britain national","license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","unit":"gCO2/kWh","description":"Archived actual estimates; forecast fields are retained but never used as model inputs.","snapshot_fetched_utc":dt.datetime.now(UTC).isoformat(),"start_utc":stamp(dt.datetime.combine(START,dt.time(),tzinfo=UTC)),"end_exclusive_utc":stamp(end),"chunks":chunks}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("TOTAL",sum(x["records"] for x in chunks),flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--out",type=pathlib.Path,default=ROOT/"data/forecast");args=parser.parse_args()
    fetch(args.out)
