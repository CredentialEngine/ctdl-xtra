"""Set up this morning's queue on the overlay Studio: Jared's AVC run quiet for 32 min, Seth's Marshall run with a note
from Claude, and Eric's WVU run waiting. Prints the three run ids. python scenario.py <overlay>"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "http://localhost:8000/api"
ACT = [sys.executable, os.path.join(os.path.dirname(__file__), "act.py"), sys.argv[1]]


def call(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"content-type": "application/json"}, method="POST" if body else "GET")
    return json.load(urllib.request.urlopen(req, timeout=120))


def start(catalog, author):
    """A run on the first rule that still has feedback since its last run (one that doesn't is refused)."""
    for r in call(f"/catalogs/{catalog}/rules/picker?class=course")["rules"]:
        if r["open"] or r["new_since_run"]:
            try:
                return call(f"/catalogs/{catalog}/agent-runs?class=course",
                            {"scope": {"kind": "rules", "rules": [r["rule"]]}, "author": author})["run"]["run_id"]
            except urllib.error.HTTPError:
                continue
    raise SystemExit(f"no rule to run on {catalog}")


def working():
    return {r["run"] for r in call("/agent-runs/queue")["working"] if r["state"] == "running"}


for r in call("/agent-runs/queue")["working"] + call("/agent-runs/queue")["waiting"]:  # a clean queue
    call(f"/catalogs/{r['catalog']}/agent-runs/{r['run']}/cancel?class={r.get('class', 'course')}", {"author": "e2e"})
time.sleep(12)
avc, mar = start("avc", "Jared Diener"), start("marshall", "Seth Alt")
for _ in range(60):
    if {avc, mar} <= working():
        break
    time.sleep(2)
wvu = start("wvu", "Eric Riddoch")
subprocess.run(ACT + ["backdate", "avc", "course", avc, "32"], check=True, capture_output=True)
subprocess.run(ACT + ["note", "marshall", "course", mar, "Read 6 open annotations on this rule; 4 say the value misses the unit."],
               check=True, capture_output=True)
print(avc, mar, wvu)
