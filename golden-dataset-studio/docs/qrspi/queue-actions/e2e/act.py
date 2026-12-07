"""Act as Claude, or as the test, on the overlay: note a run, or move a run's start back.
python act.py <overlay> note <catalog> <class> <run> <text>  |  python act.py <overlay> backdate <catalog> <class> <run> <minutes>"""
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(__file__))
import overlay  # noqa: E402

overlay.install(sys.argv[1])
from golden_datasets.agent_runs import AgentRuns, iso, now, parse  # noqa: E402
from golden_datasets.catalogs import resolve  # noqa: E402
from golden_datasets.context import Ctx  # noqa: E402

what, catalog, cls, run = sys.argv[2:6]
ar = AgentRuns(Ctx(os.environ["GOLDEN_DATASETS_ROOT"], resolve(catalog), None, cls=cls))
if what == "note":
    ar.note(run, " ".join(sys.argv[6:]), by="golden-rules agent")
elif what == "backdate":
    r = ar.live_run(run)
    m = timedelta(minutes=int(sys.argv[6]))
    ar.change(run, sent_at=iso(parse(r["sent_at"]) - m), created_at=iso(parse(r["created_at"]) - m),
              deadline=iso(now() + timedelta(minutes=60)))
print("ok", what, run)
