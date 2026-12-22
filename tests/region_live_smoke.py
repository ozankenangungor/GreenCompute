"""Optional authenticated loopback smoke; never print API keys or profile arrays."""
import argparse
import datetime as dt
import json
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--base", default="http://127.0.0.1:3000")
p.add_argument("--day", default="2026-12-11")
p.add_argument("--archive", action="store_true", help="Require verified local ML archive")
args = p.parse_args()
u = urlsplit(args.base)
assert u.scheme == "http" and u.hostname in ("127.0.0.1", "::1", "localhost")
assert not u.username and not u.password and not u.query and not u.fragment
dt.date.fromisoformat(args.day)

def api(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(args.base.rstrip("/") + "/api" + path, data=data,
                  headers={"Content-Type":"application/json"})
    with urlopen(req, timeout=30) as r:
        assert r.status == 200
        return json.load(r)

assert next(x for x in api("/regions") if x["id"] == "TR")["configured"]
for route in ("/regions/TR/historical/" + args.day, "/regions/TR/forecast"):
    profile = api(route)
    assert (profile["region"], profile["unit"], profile["data_resolution_minutes"]) == (
        "TR", "gCO₂eq/kWh", 60)
    values = profile["intensities"]
    assert len(values) == 48 and values[::2] == values[1::2]
    task = dict(id="demo", name="Demo", duration_slots=2, deadline_slot=48, power_w=100)
    comparison = api("/compare", dict(tasks=[task], profile=profile))
    assert comparison["profile"]["region"] == "TR"
    print("PASS:", route, "complete profile and comparison")
if args.archive:
    api("/regions/TR/ml-forecast")
    print("PASS: private TR ML endpoint")
