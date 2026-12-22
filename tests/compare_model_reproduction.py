"""Check fresh model training against the pinned archived prediction vectors."""
import json
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
original=json.loads((root/"experiments/forecast/forecast_results.json").read_text())
fresh=json.loads(Path(sys.argv[1]).read_text())
assert original["data_manifest_sha256"]==fresh["data_manifest_sha256"]
assert original["model_params"]==fresh["model_params"]
assert original["splits"]==fresh["splits"]
max_delta=0
n=0
for split in ("validation","test"):
    for old,new in zip(original[split+"_days"],fresh[split+"_days"],strict=True):
        assert old["date"]==new["date"] and old["actual"]==new["actual"]
        assert old["daily_naive"]==new["daily_naive"] and old["weekly_naive"]==new["weekly_naive"]
        for x,y in zip(old["ml"],new["ml"],strict=True):
            max_delta=max(max_delta,abs(x-y));n+=1
# Floating point implementations can differ at integer rounding boundaries.
assert max_delta<=1, f"Model reproduction drift: max {max_delta} gCO2/kWh"
print(f"PASS: {n} retrained ML predictions; maximum absolute difference {max_delta} gCO2/kWh.")
