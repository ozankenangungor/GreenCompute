"""Measure local comparison request latency including response read/JSON parsing.
Start GreenCompute with a local disposable database, then:
python3 tests/performance_smoke.py http://127.0.0.1:3000
"""
import json
import math
import statistics
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000"
def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200
        result = json.loads(resp.read())
    return result, (time.perf_counter() - start) * 1000

profiles, _ = request("/api/profiles")
assert len(profiles) == 30
rows = []
for count in (24, 48):
    tasks = [{"id": str(i), "name": f"Test task {i}", "duration_slots": 1,
              "deadline_slot": 48, "power_w": 50 + 25*(i % 9)} for i in range(count)]
    for _ in range(3):
        request("/api/compare", {"tasks": tasks, "profile": profiles[0]})
    samples = []
    for profile in profiles:
        response, elapsed = request("/api/compare", {"tasks": tasks, "profile": profile})
        plans = response["comparison"]["plans"]
        assert len(plans) == 3 and all(len(p["placements"]) == count for p in plans)
        assert plans[2]["metrics"]["deadline_misses"] == 0
        samples.append(elapsed)
    p95 = sorted(samples)[math.ceil(.95*len(samples))-1]
    rows.append({"tasks":count,"requests":len(samples),"median_ms":round(statistics.median(samples),3),
                 "p95_ms":round(p95,3),"max_ms":round(max(samples),3),
                 "within_2_seconds":sum(t <= 2000 for t in samples),
                 "samples_ms":[round(t,3) for t in samples]})
print(json.dumps({"scope":"local loopback /api/compare, response read and JSON parsing, no browser rendering",
                  "build":"local debug server","warmups_per_size":3,"results":rows},indent=2))
assert all(r["within_2_seconds"] == r["requests"] for r in rows)
