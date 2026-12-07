"""The Studio on live catalog data with every write kept local (overlay.py), K2 = the fake, the score loop off (it
would score real extract outputs). python serve.py <overlay folder> <port> <k2 url>"""
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
import overlay  # noqa: E402

overlay.install(sys.argv[1])
from golden_datasets.server import app as appmod  # noqa: E402

_start = appmod.start_background_loops


def loops_without_scores(app):
    import threading
    threading.Thread(target=app.state.studio.queue.loop, args=(threading.Event(),), name="agent-runs", daemon=True).start()


appmod.start_background_loops = loops_without_scores
from golden_datasets.server.state import Studio  # noqa: E402

Studio.warm_home = lambda self: None
from golden_datasets.cli import main  # noqa: E402

sys.exit(main(["serve", "--port", sys.argv[2], "--k2-url", sys.argv[3]]))
