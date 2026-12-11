"""The miss sample: a seeded random draw of pages the sweep did not claim, checked by hand.

Run from golden-dataset-studio/ after sweep_competencies.py:

    uv run python docs/qrspi/competencies/research/scripts/miss_sample.py            # writes research/miss-sample.csv
    uv run python docs/qrspi/competencies/research/scripts/miss_sample.py excerpts   # prints what the reader read

Draw: see draw(). Per catalog, 25 `maybe` pages (all of them when fewer) and no-signal pages up to 50, picked by
walking a seeded shuffle of all the catalog's pages, so the sample can say something about both tiers.

Verdicts were written by hand into scripts/miss_verdicts.csv (url, verdict, quote, note) after reading each page's own
content (the `excerpts` mode prints exactly that content: the page's name, its outcome-word lines with context, and
every list item). Verdicts:
  none          no list of what a learner will be able to do on the page
  prose-only    an outcome sentence inside prose, no lead-in + list (not a framework under the settled rule)
  excluded      a list that the settled rule leaves out (gen-ed / institutional / department / admission ...)
  missed        a framework the sweep should have found (lead-in + list on the parent's own page)
"""

from __future__ import annotations

import csv
import random
import sys
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(HERE))
import sweep_competencies as sc  # noqa: E402

from golden_datasets.engine import parse, select  # noqa: E402

SEED = 20261209
PER_CATALOG = 50
MAYBE_SHARE = 25


def draw() -> list[dict]:
    """Per catalog: every distinct page, sorted by URL, shuffled once with a seeded generator; then walk that order
    and keep the first MAYBE_SHARE `maybe` pages and fill up to PER_CATALOG with `no-signal` pages. Walking a fixed
    order (instead of sampling the current maybe / no-signal lists) keeps the sample stable when a sweep fix moves a
    page into `claimed`: only that page drops out and the next one in the order takes its place."""
    pages = list(csv.DictReader(open(OUT / "pages.csv", newline="")))
    out = []
    for cat in sc.CATS:
        order = sorted((r for r in pages if r["catalog"] == cat), key=lambda r: r["url"])
        random.Random(f"{SEED}-{cat}").shuffle(order)
        n_maybe = sum(r["tier"] == "maybe" for r in order)
        want_maybe = min(MAYBE_SHARE, n_maybe)
        m = [r for r in order if r["tier"] == "maybe"][:want_maybe]
        n = [r for r in order if r["tier"] == "no-signal"][:PER_CATALOG - len(m)]
        out += sorted(m, key=lambda r: r["url"]) + sorted(n, key=lambda r: r["url"])
    return out


def own_lines(r: dict) -> list[str]:
    cfg = sc.csweep.CATALOGS[r["catalog"]]
    doc = parse((sc.csweep.DATA / cfg["folder"] / cfg["crawl"] / "pages" / f"{r['stem']}.html").read_bytes())
    roots = select(doc, cfg["root"], True)
    root = deepcopy(roots[0] if roots else doc.find(".//body"))
    for el in select(root, sc.csweep.FURNITURE + ", " + sc.TABSTRIP):
        if el.getparent() is not None:
            el.drop_tree()
    return sc.lines_of(root)


def excerpts() -> None:
    for i, r in enumerate(draw(), 1):
        lines = own_lines(r)
        print(f"\n### {i} {r['catalog']} {r['kind']} {r['tier']} {r['url']}\n    name: {r['name']}  lines: {len(lines)}")
        shown = set()
        for k, ln in enumerate(lines):
            if sc.MAYBE.search(ln.text) or sc.SENT_LEADIN.search(ln.text) or sc.HEAD_LEADIN.match(ln.text):
                for x in lines[max(0, k - 1):k + 4]:
                    if x.i not in shown:
                        shown.add(x.i)
                        print(f"    {x.i:4d} {'li' if x.li_depth else '  '} {x.text[:220]}")
        if not shown:  # no outcome words: show the start of the page's own text
            for x in lines[:8]:
                shown.add(x.i)
                print(f"    {x.i:4d} {'li' if x.li_depth else '  '} {x.text[:160]}")
        lis = [x for x in lines if x.li_depth and x.i not in shown]
        if lis:
            print(f"    [{len(lis)} other list items] " + " | ".join(x.text[:60] for x in lis[:12]))


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "excerpts":
        excerpts()
        return 0
    verdicts = {v["url"]: v for v in csv.DictReader(open(HERE / "miss_verdicts.csv", newline=""))}
    rows = []
    for i, r in enumerate(draw(), 1):
        v = verdicts.get(r["url"], {})
        rows.append({"catalog": r["catalog"], "i": i, "url": r["url"], "kind": r["kind"], "tier": r["tier"],
                     "name": r["name"], "sweep_lead_ins": r["lead_ins"], "verdict": v.get("verdict", ""),
                     "quote": v.get("quote", ""), "note": v.get("note", "")})
    with open(OUT / "miss-sample.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    missing = [r["url"] for r in rows if not r["verdict"]]
    print(len(rows), "rows;", len(missing), "without a verdict", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
