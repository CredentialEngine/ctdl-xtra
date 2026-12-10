"""Step A audit: a blind, independent second pass over a seeded 10% sample of credentials-draft.csv.

Run from golden-dataset-studio/:

    uv run python docs/qrspi/credentials/research/scripts/audit_sample.py blind     # writes audit/blind-sample.csv
    uv run python docs/qrspi/credentials/research/scripts/audit_sample.py compare   # writes audit/agreement.csv

`blind` draws the sample (random.Random(20261207), 10% of rows) and writes only what a reader needs to label it:
the page URL, kind, the mention (the credential's printed name or section heading), its index on the page, and
the page's name, first headings and first paragraph read from the saved HTML. The draft label, award text, rule
and confidence are left out. The second pass (audit/second-pass-labels.csv) was written by reading that file and
the page text, applying the same name-only rule by hand, before `compare` joined it to the draft.
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sweep  # noqa: E402
from credentials_draft import first_headings, first_paragraph  # noqa: E402

from golden_datasets.engine import parse, select  # noqa: E402

OUT = HERE.parent
AUD = OUT / "audit"
SEED = 20261207


def blind() -> None:
    rows = list(csv.DictReader(open(OUT / "credentials-draft.csv", newline="")))
    n = round(len(rows) * 0.10)
    idx = sorted(random.Random(SEED).sample(range(len(rows)), n))
    out = []
    for i in idx:
        r = rows[i]
        cfg = sweep.CATALOGS[r["catalog"]]
        doc = parse((sweep.DATA / cfg["folder"] / cfg["crawl"] / "pages" / f"{r['stem']}.html").read_bytes())
        name, *_ = sweep.page_content(doc, cfg)
        roots = select(doc, cfg["root"], True)
        root = roots[0] if roots else doc
        out.append({"row": i, "catalog": r["catalog"], "url": r["url"], "page_kind": r["page_kind"],
                    "record_index_on_page": r["record_index_on_page"], "mention": r["name"], "page_name": name,
                    "headings": " | ".join(first_headings(root, 4))[:300], "first_paragraph": first_paragraph(root)[:220]})
    AUD.mkdir(exist_ok=True)
    with open(AUD / "blind-sample.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(n, "rows sampled", file=sys.stderr)


def compare() -> None:
    # The sample was drawn from, and blind-labelled against, the draft as it stood (frozen copy). The audit then
    # fixed four rules; `now` checks the second pass against the regenerated credentials-draft.csv too.
    rows = list(csv.DictReader(open(AUD / "credentials-draft-as-audited.csv", newline="")))
    cur: dict[tuple, str] = {}
    for c in csv.DictReader(open(OUT / "credentials-draft.csv", newline="")):
        cur[(c["url"], c["record_index_on_page"], c["name"])] = c["subtype"]
        cur.setdefault((c["url"], c["record_index_on_page"]), c["subtype"])
        cur.setdefault((c["url"], c["name"]), c["subtype"])  # a section whose index moved
    second = {int(r["row"]): r for r in csv.DictReader(open(AUD / "second-pass-labels.csv", newline=""))}
    out, agree = [], 0
    for i, s in sorted(second.items()):
        d = rows[i]
        ok = d["subtype"] == s["subtype"]
        agree += ok
        out.append({"row": i, "catalog": d["catalog"], "url": d["url"], "mention": d["name"],
                    "draft": d["subtype"], "draft_rule": d["rule_matched"], "draft_confidence": d["confidence"],
                    "second_pass": s["subtype"], "agree": int(ok), "note": s.get("note", ""),
                    "draft_after_fixes": cur.get((d["url"], d["record_index_on_page"], d["name"]),
                                                 cur.get((d["url"], d["record_index_on_page"]), "absent")
                                                 if d["source"] == "heading"
                                                 else cur.get((d["url"], d["name"]), "absent")
                                                 if d["source"] == "section" else "absent")})
    with open(AUD / "agreement.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    hi = [o for o in out if o["draft_confidence"] == "high"]
    lo = [o for o in out if o["draft_confidence"] == "low"]
    print(f"agreement {agree}/{len(out)} = {agree / len(out):.1%}; "
          f"high-confidence {sum(o['agree'] for o in hi)}/{len(hi)}; low {sum(o['agree'] for o in lo)}/{len(lo)}")
    now = sum(o["draft_after_fixes"] == o["second_pass"]
              or o["draft_after_fixes"] == "absent" and o["second_pass"] in ("none", "duplicate") for o in out)
    print(f"after the audit's rule fixes: {now}/{len(out)} = {now / len(out):.1%}")
    for o in out:
        if not o["agree"]:
            print(f"  row {o['row']} {o['catalog']} {o['mention'][:60]!r}: draft {o['draft']} ({o['draft_rule']}) "
                  f"vs second {o['second_pass']} | now {o['draft_after_fixes']} | {o['note']}")


if __name__ == "__main__":
    {"blind": blind, "compare": compare}[sys.argv[1]]()
