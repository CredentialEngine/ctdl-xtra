"""Serve the Studio read-only: no background loops, no warmers, and every Azure write raises."""
import sys
from golden_datasets import storage
from golden_datasets.server import app as appmod

def refuse(self, path, *a, **k):
    print(f"READ-ONLY: refused write to {path}", file=sys.stderr)
    raise PermissionError(f"read-only: {path}")
for m in ("write_bytes", "write_file", "append", "_append_block", "delete", "copy_from_url"):
    setattr(storage.AzureRoot, m, refuse)
appmod.start_background_loops = lambda app: None
from golden_datasets.server.state import Studio
Studio.warm_crawls = lambda self: None
Studio.warm_home = lambda self: None
from golden_datasets.cli import main
sys.exit(main(["serve", "--port", "8000"]))
