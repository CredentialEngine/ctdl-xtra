"""Publish the first-pass Credential rules into a LOCAL root (never Azure), as each catalog's first Credential ruleset.

    L=~/studio-local/credentials
    env -u AZURE_STORAGE_CONNECTION_STRING GOLDEN_DATASETS_ROOT=$L/root \
      GOLDEN_DATASETS_CRAWLS_ROOT=~/review-ui-v3-data/xtra-cli-output GOLDEN_DATASETS_CACHE=$L/cache \
      uv run python docs/qrspi/credentials/build/load_local.py wvu [avc ...]

The settings (content root, signal settings) are copied from the catalog's latest LearningProgram ruleset.
"""
import json
import os
import sys
from pathlib import Path

from golden_datasets.cli import main

HERE = Path(__file__).resolve().parent


def main_(cats: list[str]) -> None:
    root = Path(os.environ["GOLDEN_DATASETS_ROOT"])
    assert not str(root).startswith("azure"), "local roots only"
    sys.path.insert(0, str(HERE))
    from make_rules import CATALOG_IDS

    for cat in cats:
        cid = CATALOG_IDS[cat]
        lp = sorted((root / cid / "learningprogram" / "rulesets").glob("v*.json"))
        settings = json.loads(lp[-1].read_text())["settings"] if lp else {"content_root": "body"}
        draft = json.loads((HERE / "rules" / f"{cat}.json").read_text())
        draft = {"catalog": cid, "base_ruleset": None, "settings": settings, "rules": draft["rules"]}
        out = HERE / "out" / f"{cat}-draft.json"
        out.write_text(json.dumps(draft, indent=1, ensure_ascii=False))
        print("==", cat, flush=True)
        rc = main(["rule", "publish", "--class", "credential", "--catalog", cid, str(out),
                   "--note", "First-pass Credential rules (docs/qrspi/credentials/build)",
                   "--by", "Claude Code (first pass)"])
        if rc:
            sys.exit(rc)


if __name__ == "__main__":  # extraction's worker processes import this file again
    main_(sys.argv[1:])
