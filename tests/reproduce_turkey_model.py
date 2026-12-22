"""Refit the private TR models without overwriting evidence or printing data arrays."""
import datetime as dt
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forecast import turkey_experiment as t

first, end, values, digest = t.load_history()
report = json.loads(t.OUT.read_text())
assert report["data_manifest_sha256"] == digest
splits = report["splits"]
validation = dt.date.fromisoformat(splits["validation_start"])
test = dt.date.fromisoformat(splits["test_start"])
for name, cutoff, start, stop in (
    ("validation", validation, validation, test),
    ("test", test, test, end),
):
    model, _ = t.fit(values, first, cutoff)
    assert t.expand(t.evaluate(values, first, model, start, stop)) == report[name + "_days"]
print(f"PASS: {24 * (end - validation).days} native hourly forecasts exactly reproduced.")
