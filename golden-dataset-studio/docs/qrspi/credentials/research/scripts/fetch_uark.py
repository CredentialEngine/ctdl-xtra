"""Read-only download of the UARK crawl from Azure into the local mirror.

Lists and downloads blobs only (no writes to Azure). Needs a read SAS for the xtra-cli-output
container in AZURE_STORAGE_SAS_XTRA_CLI_OUTPUT. Skips files that already exist locally with the same size.

    export AZURE_STORAGE_SAS_XTRA_CLI_OUTPUT='<read SAS>'
    uv run python fetch_uark.py
"""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from azure.storage.blob import ContainerClient

CRAWL = "training-uark-edu-portal-training/2026-10-22T21-04-51Z/"
WANT = ("pages/", "discovery/", "crawl.json", "failed.jsonl", "state.json")
DEST = Path.home() / "review-ui-v3-data" / "xtra-cli-output"

cc = ContainerClient("https://ceteststorage.blob.core.windows.net", "xtra-cli-output",
                     credential=os.environ["AZURE_STORAGE_SAS_XTRA_CLI_OUTPUT"].lstrip("?"))
blobs = [b for b in cc.list_blobs(name_starts_with=CRAWL) if b.name[len(CRAWL):].startswith(WANT)]


def get(b):
    out = DEST / b.name
    if out.exists() and out.stat().st_size == b.size:
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(cc.download_blob(b.name).readall())
    return 1


with ThreadPoolExecutor(8) as ex:
    n = sum(ex.map(get, blobs))
print(f"{len(blobs)} blobs wanted, {n} downloaded to {DEST / CRAWL}")
