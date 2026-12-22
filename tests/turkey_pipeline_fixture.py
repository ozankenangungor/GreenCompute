"""Full pipeline integration with SYNTHETIC test data in a disposable directory.

It does not contact the provider, create program-visible private archives, or
publish any fixture performance numbers. Run with the pinned Python environment
and a compiled Rust forecast_benchmark executable.
"""
from contextlib import redirect_stdout
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"forecast"))
import turkey_experiment as tr
import verify_turkey_experiment as verify

binary=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix="greencompute-synthetic-test-") as tmp:
    root=Path(tmp);tr.DATA=root/"synthetic-data";tr.OUT=root/"synthetic-results/turkey_forecast.json"
    verify.DATA=tr.DATA;verify.RESULTS=tr.OUT.parent
    first=dt.date(2026,1,1);start=tr.utc(first);end=start+52*tr.DAY
    manifest=dict(schema_version=1,source=tr.SOURCE,resolution_minutes=60,start_utc=start.isoformat(),
                  end_exclusive_utc=end.isoformat(),chunks=[],test_fixture_only=True)
    cursor=start
    while cursor<end:
        stop=min(cursor+7*tr.DAY,end)
        rows=[]
        for i in range(int((stop-cursor).total_seconds()//3600)):
            t=cursor+i*tr.HOUR
            # Artificial periodic function; never represented as real observations.
            value=180+(t.hour*11+t.day*3)%210+0.25
            rows.append(dict(datetime=t.isoformat(),value=value))
        raw=json.dumps(dict(zone="TR",unit="gCO₂eq/kWh",flowTraced=True,emissionFactorType="direct",
                            temporalGranularity="hourly",resamplingMethod="NONE",data=rows,test_fixture_only=True)).encode()
        name=cursor.strftime("%Y%m%d")+".json"
        tr.save_private(tr.DATA/name,raw)
        manifest["chunks"].append(dict(file=name,sha256=hashlib.sha256(raw).hexdigest(),records=len(rows),
                                       start_utc=cursor.isoformat(),end_exclusive_utc=stop.isoformat()))
        cursor=stop
    tr.save_private(tr.DATA/"manifest.json",json.dumps(manifest).encode())
    with redirect_stdout(io.StringIO()):
        tr.train(first+38*tr.DAY,first+45*tr.DAY)
    with (verify.RESULTS/"turkey_scheduling.json").open("wb") as output:
        subprocess.run([str(binary),"--turkey",str(tr.OUT)],stdout=output,check=True)
    with redirect_stdout(io.StringIO()):
        verify.audit()
print("PASS: SYNTHETIC ONLY — full private-directory collection format, chronological hourly training, Rust scheduling and independent audit. No real Türkiye results generated or retained.")
