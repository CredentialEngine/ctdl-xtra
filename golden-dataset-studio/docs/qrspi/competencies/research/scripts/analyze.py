"""Tables for inventory.md, computed from the sweep's CSVs (prints Markdown to stdout).

    uv run python docs/qrspi/competencies/research/scripts/analyze.py

Reads research/pages.csv, frameworks-draft.csv, competencies-draft.csv, miss-sample.csv. Writes nothing.
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
CATS = ["avc", "ccsf", "marshall", "ualr", "wvu"]


def rows(name):
    return list(csv.DictReader(open(OUT / name, newline="")))


def table(head, body):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for r in body:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


def main():
    P, F, C, M = rows("pages.csv"), rows("frameworks-draft.csv"), rows("competencies-draft.csv"), rows("miss-sample.csv")
    inc = [f for f in F if f["included"] == "1"]

    print("## Pages by tier and page kind\n")
    kinds = sorted({p["kind"] for p in P})
    body = []
    for cat in CATS:
        for tier in ("claimed", "maybe", "no-signal"):
            c = Counter(p["kind"] for p in P if p["catalog"] == cat and p["tier"] == tier)
            body.append([cat, tier] + [c.get(k, 0) for k in kinds] + [sum(c.values())])
    table(["catalog", "tier"] + kinds + ["all"], body)

    print("## Included frameworks / competencies by catalog and parent kind\n")
    pk = sorted({f["parent_kind"] for f in inc})
    body = []
    for cat in CATS:
        r = [cat]
        for k in pk:
            fs = [f for f in inc if f["catalog"] == cat and f["parent_kind"] == k]
            r.append(f"{len(fs)} / {sum(int(f['n_competencies']) for f in fs)}")
        fs = [f for f in inc if f["catalog"] == cat]
        pages = len({f["url"] for f in fs})
        r += [f"{len(fs)} / {sum(int(f['n_competencies']) for f in fs)}", pages]
        body.append(r)
    table(["catalog"] + pk + ["all", "pages"], body)

    print("## Excluded frameworks by reason\n")
    reasons = sorted({f["excluded_reason"] for f in F if f["included"] != "1"})
    body = [[cat] + [sum(1 for f in F if f["catalog"] == cat and f["excluded_reason"] == r) for r in reasons] for cat in CATS]
    table(["catalog"] + reasons, body)

    print("## Statements per included framework\n")
    buckets = [(1, 1), (2, 3), (4, 6), (7, 10), (11, 20), (21, 999)]
    body = []
    for cat in CATS:
        n = [int(f["n_competencies"]) for f in inc if f["catalog"] == cat]
        if not n:
            body.append([cat, 0, "", "", ""] + [0] * len(buckets))
            continue
        body.append([cat, len(n), min(n), statistics.median(n), max(n)]
                    + [sum(lo <= x <= hi for x in n) for lo, hi in buckets])
    table(["catalog", "frameworks", "min", "median", "max"] + [f"{lo}-{hi}" if hi < 999 else f"{lo}+" for lo, hi in buckets], body)

    print("## List forms (included)\n")
    body = []
    for cat in CATS:
        c = Counter(f["list_form"] for f in inc if f["catalog"] == cat)
        for form, n in c.most_common():
            ex = next(f for f in inc if f["catalog"] == cat and f["list_form"] == form)
            body.append([cat, form, n, ex["url"], ex["first_competency"][:90].replace("|", "/")])
    table(["catalog", "form", "frameworks", "example page", "first competency"], body)

    print("## Containers and hidden text (included)\n")
    body = []
    for cat in CATS:
        fs = [f for f in inc if f["catalog"] == cat]
        c = Counter(f["container"] for f in fs)
        body.append([cat, c.get("none", 0), c.get("tab", 0), c.get("accordion", 0),
                     sum(f["hidden_in_saved_html"] == "1" for f in fs)])
    table(["catalog", "plain", "tab", "accordion", "aria-hidden in saved HTML"], body)

    print("## Shape (included)\n")
    body = []
    for cat in CATS:
        fs = [f for f in inc if f["catalog"] == cat]
        per_page = Counter(f["url"] for f in fs)
        body.append([cat, sum(f["has_sub_points"] == "1" for f in fs), sum(int(f["n_groups"]) > 1 for f in fs),
                     sum(1 for n in per_page.values() if n > 1), max(per_page.values() or [0]),
                     sum(f["nested_lead_in"] != "" for f in fs), sum(f["lead_in_heading"] == "" for f in fs)])
    table(["catalog", "with sub-points", "with category sub-headings", "pages with >1 framework", "max on one page",
           "nested lead-in", "no heading (sentence lead-in only)"], body)

    print("## Lead-in headings (included, top 8 per catalog)\n")
    body = []
    for cat in CATS:
        c = Counter((f["lead_in_heading"] or "(sentence) " + f["intro_sentence"][:50]).strip()
                    for f in inc if f["catalog"] == cat)
        for h, n in c.most_common(8):
            body.append([cat, h.replace("|", "/"), n])
    table(["catalog", "lead-in", "frameworks"], body)

    print("## Framework ID collisions (same proposed id on more than one page)\n")
    by_id = defaultdict(list)
    for f in inc:
        by_id[(f["catalog"], f["proposed_id"])].append(f)
    body = []
    for cat in CATS:
        coll = {k: v for k, v in by_id.items() if k[0] == cat and len({f["url"] for f in v}) > 1}
        same_page = {k: v for k, v in by_id.items() if k[0] == cat and len(v) > len({f["url"] for f in v})}
        ex = next(iter(sorted(coll)), None)
        body.append([cat, len(coll), sum(len(v) for v in coll.values()), len(same_page),
                     ex[1] if ex else "", " , ".join(sorted({f["url"] for f in coll[ex]})[:2]) if ex else ""])
    table(["catalog", "ids shared across pages", "frameworks involved", "ids repeated on one page", "example id", "example pages"], body)

    print("## Identical competency text\n")
    body = []
    for cat in CATS:
        cs = [c for c in C if c["catalog"] == cat]
        within = Counter((c["url"], c["framework_seq_on_page"], c["proposed_id"]) for c in cs)
        dup_within = sum(n - 1 for n in within.values() if n > 1)
        text_frameworks = defaultdict(set)
        for c in cs:
            text_frameworks[" ".join(c["text"].lower().split())].add((c["url"], c["framework_seq_on_page"]))
        shared = {t: v for t, v in text_frameworks.items() if len(v) > 1}
        top = max(shared.items(), key=lambda kv: (len(kv[1]), kv[0]), default=None)
        body.append([cat, len(cs), dup_within, len(shared),
                     f"{len(top[1])}x: {top[0][:70]}" if top else ""])
    table(["catalog", "competencies", "duplicates inside one framework", "texts in >1 framework", "most repeated"], body)

    print("## Program / credential overlap (included frameworks whose parent is a program)\n")
    body = []
    for cat in CATS:
        fs = [f for f in inc if f["catalog"] == cat and f["parent_kind"] == "program"]
        if not fs:
            body.append([cat, 0, 0, 0, 0, ""])
            continue
        ex = next((f for f in fs if f["links_to_other_credential_pages"] != "0"), None)
        body.append([cat, len(fs),
                     sum(f["page_is_credential_candidate"] == "1" for f in fs),
                     sum(f["credentials_named_on_page"] != "0" for f in fs),
                     sum(f["links_to_other_credential_pages"] != "0" for f in fs),
                     f"{ex['url']} -> {ex['linked_credential_page_example']}" if ex else ""])
    table(["catalog", "program frameworks", "page is a Credential candidate", "page names a credential itself",
           "page links to another credential page", "example link"], body)

    print("## Lists excluded because the page is a department / college / index page: printed on a program page too?\n")
    norm = lambda s: " ".join(s.lower().split())
    where = defaultdict(set)
    for c in C:
        where[norm(c["text"])].add(c["url"])
    body = []
    for f in F:
        if f["excluded_reason"].startswith("parent-is-") and f["excluded_reason"] != "parent-is-other-page":
            hit = sorted(where.get(norm(f["first_competency"]), ()))
            body.append([f["catalog"], f["excluded_reason"], f["url"], (f["lead_in_heading"] or f["intro_sentence"])[:60].replace("|", "/"),
                         f["n_competencies"], hit[0] if hit else "nowhere else"])
    table(["catalog", "reason", "page", "lead-in", "statements", "first statement also on an included page"], body)
    print(f"{sum(r[-1] != 'nowhere else' for r in body)} of {len(body)} such lists have their first statement on an included page.\n")

    print("## Miss sample\n")
    body = []
    for cat in CATS:
        ms = [m for m in M if m["catalog"] == cat]
        c = Counter(m["verdict"] for m in ms)
        body.append([cat, len(ms), sum(m["tier"] == "maybe" for m in ms), c.get("none", 0), c.get("prose-only", 0),
                     c.get("excluded", 0), c.get("missed", 0)])
    table(["catalog", "sampled", "of which maybe", "none", "prose-only", "excluded", "missed"], body)


if __name__ == "__main__":
    main()
