"""Tables for inventory.md, the crawl-coverage check and the seeded miss sample (read-only).

Run after sweep.py, from the repo's golden-dataset-studio folder:

    uv run python docs/qrspi/credentials/research/scripts/analyze.py

Reads   research/pages.csv, research/award_hits.parquet, and the listing pages' HTML from the local crawl mirror.
Writes  research/tables.md              every table quoted in inventory.md
        research/rare_hits.csv          every Badge / Micro-credential / Certification / License / Apprenticeship /
                                        Diploma lexicon hit, with URL and quote
        research/non_program_candidates.csv
        research/coverage.csv           one row per link on each catalog's own program listing, and per program
                                        page the listing does not link
        research/miss-sample.csv        the seeded random sample of non-candidate pages to check by hand
"""

from __future__ import annotations

import csv
import math
import random
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sweep import CATALOGS, DATA, norm_url  # noqa: E402

from golden_datasets.engine import parse, select  # noqa: E402

OUT = Path(__file__).resolve().parent.parent
ORDER = ["avc", "ccsf", "marshall", "ualr", "wvu", "uark"]
RARE = ["badge", "microcredential", "certification", "license", "apprenticeship", "diploma"]
SEED = 20261207
CONF, MAX_MISS = 0.95, 0.05

# Each catalog's own "all programs" listing(s), and which links on it are program links.
LISTINGS = {
    "avc": (["https://avc.elumenapp.com/catalog/2026-27/allprograms"], r"/catalog/[^/]+/program/"),
    "ccsf": (["https://ccsf.curricunet.com/catalog/iq/programs/all-by-department"], r"/catalog/iq/programs/[^/]+/\d+/\d+$"),
    "marshall": (["https://catalog.marshall.edu/undergraduate/programs-az", "https://catalog.marshall.edu/graduate/programs-az"],
                 r"/programs-az/[^/]+/[^/]+"),
    "ualr": (["https://catalog.ualr.edu/content.php?catoid=43&navoid=5048", "https://catalog.ualr.edu/content.php?catoid=42&navoid=4919"],
             r"/preview_program\.php\?"),
    "wvu": (["https://catalog.wvu.edu/programs"], r"^https://catalog\.wvu\.edu/(?:undergraduate|graduate|professional|potomacstatecollegeofwvu|westvirginiauniversityinstituteoftechnology)/.+"),
    "uark": (["https://training.uark.edu/portal/training?cmd=programs", "https://training.uark.edu/portal/training?cmd=courses"],
             r"cmd=catalog&course=|cmd=(?!courses|programs|login)[a-z-]+$"),
}


def load():
    pages = list(csv.DictReader(open(OUT / "pages.csv")))
    import pyarrow.parquet as pq

    hits = [{k: ("" if v is None else str(v)) for k, v in r.items()}
            for r in pq.read_table(OUT / "award_hits.parquet").to_pylist()]
    return pages, hits


def ranked(c: Counter, n: int | None = None) -> list:
    """Counter.most_common with ties broken by key, so the tables don't depend on set order."""
    items = sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0])))
    return items[:n] if n else items


def md_table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return "\n".join(out)


def form(h: dict) -> str:
    if h["lexicon_id"] in ("dotted_deg", "undotted_deg", "ca_transfer", "certified", "x_cert", "cert_in"):
        return h["text"]
    t = h["text"].lower().replace("’", "'")
    return re.sub(r"\b(certificate|degree|diploma|license|licence|certification|badge|credential|minor|concentration"
                  r"|track|doctorate|apprenticeship|emphase)s\b", r"\1", t).replace("emphase", "emphasis")


# --- section 3 ---------------------------------------------------------------------------------------------------------
def totals(pages) -> str:
    rows = []
    for cat in ORDER:
        ps = [p for p in pages if p["catalog"] == cat]
        k = Counter(p["kind"] for p in ps)
        kc = Counter(p["kind"] for p in ps if p["candidate"] == "1")
        cand = sum(p["candidate"] == "1" for p in ps)
        saved = sum(int(p["copies"]) for p in ps)
        rows.append([cat, saved, len(ps), cand, len(ps) - cand,
                     *[f"{kc.get(x, 0)}/{k.get(x, 0)}" for x in ("program", "department", "course", "index", "other", "people", "login")]])
    n = len(pages)
    c = sum(p["candidate"] == "1" for p in pages)
    rows.append(["**all**", sum(int(p["copies"]) for p in pages), n, c, n - c, *[
        f"{sum(1 for p in pages if p['kind'] == x and p['candidate'] == '1')}/{sum(1 for p in pages if p['kind'] == x)}"
        for x in ("program", "department", "course", "index", "other", "people", "login")]])
    return md_table(["catalog", "saved pages", "distinct pages", "candidate", "non-candidate",
                     "program (cand/all)", "department", "course", "index", "other", "people", "login"], rows)


def reasons(pages) -> str:
    rows = []
    for cat in ORDER:
        ps = [p for p in pages if p["catalog"] == cat and p["candidate"] == "1"]
        c = Counter(p["candidate_reasons"] for p in ps)
        only_prog = c.get("S1", 0) + sum(v for k, v in c.items() if k.startswith("S1+"))
        rows.append([cat, len(ps), only_prog, len(ps) - only_prog,
                     sum("S2" in p["candidate_reasons"] for p in ps if p["kind"] != "program"),
                     sum("S3" in p["candidate_reasons"] for p in ps if p["kind"] != "program"),
                     sum("S4" in p["candidate_reasons"] for p in ps if p["kind"] != "program"),
                     sum("S5" in p["candidate_reasons"] for p in ps if p["kind"] != "program")])
    return md_table(["catalog", "candidates", "program pages (S1)", "other candidates", "of which S2 name",
                     "S3 heading", "S4 award statement", "S5 self-described certificate"], rows)


def families(pages, hits) -> str:
    fams = ["degree", "certificate", "microcredential", "badge", "certification", "license", "diploma",
            "apprenticeship", "program-part"]
    by = defaultdict(set)
    for h in hits:
        by[(h["catalog"], h["family"])].add(h["url"])
    rows = [[cat, *[len(by[(cat, f)]) for f in fams]] for cat in ORDER]
    return md_table(["catalog (pages with >=1 hit)", *fams], rows)


def top_forms(hits, n=15) -> str:
    out = []
    for cat in ORDER:
        hs = [h for h in hits if h["catalog"] == cat and h["specific"] == "1" and h["family"] != "program-part"]
        hits_c = Counter(form(h) for h in hs)
        pages_c = Counter(f for f, _ in {(form(h), h["url"]) for h in hs})
        cand = Counter(f for f, _ in {(form(h), h["url"]) for h in hs if h["candidate"] == "1"})
        rows = [[f"`{f}`", v, pages_c[f], cand[f]] for f, v in ranked(hits_c, n)]
        out.append(f"**{cat}** ({len(hs)} specific award strings, {len(hits_c)} distinct forms)\n\n"
                   + md_table(["form", "hits", "pages", "candidate pages"], rows))
    return "\n\n".join(out)


def title_forms(pages, hits) -> str:
    """Award forms in the *names* of program pages: the closest thing to a per-credential count."""
    out = []
    for cat in ORDER:
        hs = [h for h in hits if h["catalog"] == cat and h["kind"] == "program" and h["in_name"] == "1"
              and (h["specific"] == "1" or h["family"] == "program-part")]
        c = Counter(f for f, _ in {(form(h), h["url"]) for h in hs})
        n_prog = sum(1 for p in pages if p["catalog"] == cat and p["kind"] == "program")
        with_award = len({h["url"] for h in hs if h["family"] not in ("program-part",)})
        out.append(f"**{cat}**: {n_prog} program pages, {with_award} name a credential-type award in the page name. "
                   + ", ".join(f"`{f}` {v}" for f, v in ranked(c, 25)))
    return "\n\n".join(out)


def multi(pages, hits) -> tuple[str, list[dict]]:
    name_awards = defaultdict(set)
    for h in hits:
        if h["in_name"] == "1" and h["specific"] == "1" and h["family"] != "program-part":
            name_awards[(h["catalog"], h["url"])].add(form(h))
    rows, listing = [], []
    for cat in ORDER:
        counts = Counter()
        for p in pages:
            if p["catalog"] != cat or p["candidate"] != "1":
                continue
            n_name = len(name_awards[(cat, p["url"])])
            heads = {a for a in p["named_awards_in_headings"].split("; ") if a}
            if n_name >= 2 or len(heads) >= 2:
                counts[p["kind"]] += 1
                listing.append({"catalog": cat, "kind": p["kind"], "url": p["url"], "name": p["name"],
                                "awards_in_name": "; ".join(sorted(name_awards[(cat, p["url"])])),
                                "n_named_in_headings": len(heads), "named_in_headings": "; ".join(sorted(heads))[:400]})
        rows.append([cat, sum(counts.values()), counts.get("program", 0), counts.get("department", 0),
                     counts.get("course", 0), counts.get("other", 0)])
    return md_table(["catalog", "candidate pages with >=2 credentials", "program", "department", "course", "other"],
                    rows), listing


def rare(hits) -> tuple[str, str, list[dict]]:
    rh = [h for h in hits if h["family"] in RARE]
    by_hits = Counter((h["catalog"], h["family"]) for h in rh)
    by_pages = defaultdict(set)
    for h in rh:
        by_pages[(h["catalog"], h["family"])].add(h["url"])
    rows = [[cat, *[f"{len(by_pages[(cat, f)])} / {by_hits[(cat, f)]}" for f in RARE]] for cat in ORDER]
    table = md_table(["catalog (pages / hits)", *RARE], rows)
    # named certifications and licences: "<Title Case> Certification|License", "Certified <X>"
    named = re.compile(r"((?:[A-Z][\w+&/.-]*\s){1,5}(?:Certification|Certificate|License|Licensure)\b"
                       r"|Certified(?:\s[A-Z][\w+&/-]*){1,5})")
    distinct = defaultdict(lambda: [0, None])
    for h in rh:
        if h["family"] in ("certification", "license"):
            for m in named.finditer(h["quote"]):
                key = (h["catalog"], " ".join(m.group(1).split()))
                distinct[key][0] += 1
                distinct[key][1] = distinct[key][1] or h["url"]
    lines = []
    for cat in ORDER:
        items = sorted(((k[1], v) for k, v in distinct.items() if k[0] == cat), key=lambda x: -x[1][0])
        lines.append(f"- **{cat}** ({len(items)}): " + "; ".join(f"{n} ({v[0]})" for n, v in items[:40]))
    return table, "\n".join(lines), rh


# --- section 4 ---------------------------------------------------------------------------------------------------------
# CCSF listing rows matched by hand (checked 2026-12-07 by reading the pages): the program page names differ from the
# listing's short titles beyond fuzzy matching, two program pages render without a title, and Motorcycle Technician's
# page was saved almost empty (54 characters of content), so the Studio rule does not count it as a program page.
CCSF_MANUAL = {
    "Basic Fire Academy|Certificate of Achievement": "https://ccsf.curricunet.com/catalog/iq/programs/health-safety/1965/2461",
    "Cal-GETC|Certificate of Achievement": "https://ccsf.curricunet.com/catalog/iq/programs/general-education/1801/1816",
    "CCSF HS Diploma Program|High School": "https://ccsf.curricunet.com/catalog/iq/programs/general-education/1800/1818",
    "Fundamentals Technical Support|Certificate of Accomplishment":
        "https://ccsf.curricunet.com/catalog/iq/programs/science-technology-engineering-mathematics/2052/2640",
    "Computer Programming: C++|Certificate of Achievement":  # page has no title; Program Summary names C++
        "https://ccsf.curricunet.com/catalog/iq/programs/science-technology-engineering-mathematics/2036/2606",
    "Auto Hybrid and EV Tech|Certificate of Achievement":  # page title not in an h2; text names it
        "https://ccsf.curricunet.com/catalog/iq/programs/tools-trades/2080/2799",
    "Motorcycle Technician|Associate in Science":  # crawled, kind other (near-empty render)
        "https://ccsf.curricunet.com/catalog/iq/programs/tools-trades/2108/2856",
}

_CCSF_TYPE = {"associate in science": "AS", "associate in arts": "AA", "associate in science for transfer": "AS-T",
              "associate in arts for transfer": "AA-T"}


def _key(title: str, typ: str) -> tuple[str, str]:
    t = re.sub(r"\s+(?:AA-T|AS-T|AA|AS)$", "", title.strip())
    t = re.sub(r"[^a-z0-9]+", " ", t.lower().replace("&", " and ").replace("/", " and ")).strip()
    t = re.sub(r"\b(?:and|the|for|of|in)\b", " ", t)
    t = " ".join(t.split())
    return t, typ


def ccsf_rows(doc, by_url) -> dict[str, str]:
    """CCSF's all-by-department page is a table of (Program Title, Program Type) with no link per program: match
    each row to a crawled program page by (title, type). Unmatched rows get a pseudo-URL `ccsf-listing:<title>|<type>`."""
    pages = {}
    for u, p in by_url.items():
        if p["kind"] != "program":
            continue
        parts = re.split(r"\s+[–—-]\s+", p["name"])
        if len(parts) > 1:
            typ = re.sub(r"\s+Degree$", "", parts[-1])
            pages[_key(" - ".join(parts[:-1]), typ)] = u
    rows = []
    for tr in select(doc, "#content-body table tbody tr"):
        tds = [" ".join("".join(td.itertext()).split()) for td in tr.findall("td")]
        if len(tds) >= 2 and tds[0]:
            rows.append((tds[0], tds[1], _key(tds[0], _CCSF_TYPE.get(tds[1].lower(), tds[1]))))
    out, used = {}, set()
    for title, typ, k in rows:  # exact (title, type) first
        if k in pages and pages[k] not in used:
            used.add(pages[k])
            out[pages[k]] = f"{title} ({typ})"
    for title, typ, k in rows:  # then the most similar unused page of the same type (titles are abbreviated)
        if any(v == f"{title} ({typ})" for v in out.values()):
            continue
        best = max(((SequenceMatcher(None, k[0], pk[0]).ratio(), u) for pk, u in pages.items()
                    if pk[1] == k[1] and u not in used), default=(0, None))
        if best[0] >= 0.6:
            used.add(best[1])
            out[best[1]] = f"{title} ({typ}) ~fuzzy {best[0]:.2f}"
        elif f"{title}|{typ}" in CCSF_MANUAL:
            out[CCSF_MANUAL[f"{title}|{typ}"]] = f"{title} ({typ}) ~matched by hand"
        else:
            out[f"ccsf-listing:{title}|{typ}"] = f"{title} ({typ})"
    return out


def coverage(pages) -> tuple[str, list[dict]]:
    rows_out, table = [], []
    for cat in ORDER:
        cfg = CATALOGS[cat]
        crawl = DATA / cfg["folder"] / cfg["crawl"]
        by_url = {p["url"]: p for p in pages if p["catalog"] == cat}
        programs = {u for u, p in by_url.items() if p["kind"] == "program"}
        urls, link_re = LISTINGS[cat]
        listed: dict[str, str] = {}
        for lu in urls:
            p = by_url.get(norm_url(lu))
            if p is None:
                table.append([cat, lu, "listing page not in crawl", "", "", "", ""])
                continue
            doc = parse((crawl / "pages" / f"{p['stem']}.html").read_bytes())
            if cat == "ccsf":
                listed.update(ccsf_rows(doc, by_url))
                continue
            base = doc.find(".//base")
            base_url = urljoin(lu, base.get("href")) if base is not None and base.get("href") else lu
            roots = select(doc, cfg["root"], True) or [doc]
            for a in select(roots[0] if cat != "avc" else doc, "a[href]"):
                href = urljoin(base_url, a.get("href"))
                if not href.startswith("http") or not re.search(link_re, href):
                    continue
                n = norm_url(href)
                if n != norm_url(lu):
                    listed.setdefault(n, " ".join("".join(a.itertext()).split()))
        in_crawl = {u for u in listed if u in by_url}
        as_prog = {u for u in listed if u in programs}
        missing = sorted(set(listed) - in_crawl)
        unlisted = sorted(programs - set(listed))
        for u, t in sorted(listed.items()):
            st = "program page" if u in programs else (f"in crawl as {by_url[u]['kind']}" if u in by_url else "MISSING from crawl")
            rows_out.append({"catalog": cat, "side": "listed", "url": u, "anchor_or_name": t, "status": st})
        for u in unlisted:
            rows_out.append({"catalog": cat, "side": "program page not on listing", "url": u,
                             "anchor_or_name": by_url[u]["name"], "status": "program page"})
        table.append([cat, "<br>".join(urls), len(listed), len(as_prog), len(in_crawl) - len(as_prog), len(missing),
                      len(unlisted)])
    return md_table(["catalog", "listing page(s)", "program links listed", "crawled as program page",
                     "crawled as another kind", "missing from crawl", "program pages not on listing"], table), rows_out


# --- section 5 ---------------------------------------------------------------------------------------------------------
def zero_fail_n(N: int, p: float = MAX_MISS, conf: float = CONF) -> int:
    """Smallest n such that, if >= ceil(p*N) of N non-candidate pages were misses, a simple random sample of n
    would contain at least one with probability >= conf (hypergeometric; finite population)."""
    K = max(1, math.ceil(p * N))
    for n in range(1, N + 1):
        # P(no miss in sample) = C(N-K, n) / C(N, n)
        if n > N - K:
            return n
        log_p0 = (math.lgamma(N - K + 1) - math.lgamma(N - K - n + 1)) - (math.lgamma(N + 1) - math.lgamma(N - n + 1))
        if math.exp(log_p0) <= 1 - conf:
            return n
    return N


def hyper_upper(k: int, n: int, N: int, conf: float = CONF) -> float:
    """Exact one-sided upper bound on the miss rate among N pages after k misses in a simple random sample of n:
    the largest K/N for which seeing <= k misses still has probability > 1 - conf."""
    def cdf(K):
        tot = math.comb(N, n)
        return sum(math.comb(K, i) * math.comb(N - K, n - i) for i in range(0, min(k, K) + 1)) / tot
    K = k
    while K < N and cdf(K + 1) > 1 - conf:
        K += 1
    return K / N


def sample(pages) -> tuple[str, list[dict]]:
    rng = random.Random(SEED)
    rows, table = [], []
    for cat in ORDER:
        pool = sorted((p for p in pages if p["catalog"] == cat and p["candidate"] == "0" and p["kind"] != "login"),
                      key=lambda p: p["url"])
        n = zero_fail_n(len(pool))
        pick = rng.sample(pool, n)
        kinds = Counter(p["kind"] for p in pick)
        table.append([cat, len(pool), n, ", ".join(f"{k} {v}" for k, v in ranked(kinds)),
                      f"{hyper_upper(0, n, len(pool)):.1%}", f"{hyper_upper(1, n, len(pool)):.1%}",
                      f"{hyper_upper(2, n, len(pool)):.1%}"])
        for i, p in enumerate(pick, 1):
            rows.append({"catalog": cat, "i": i, "url": p["url"], "kind": p["kind"], "name": p["name"],
                         "local_html": str(DATA / CATALOGS[cat]["folder"] / CATALOGS[cat]["crawl"] / "pages" / f"{p['stem']}.html"),
                         "award_forms": p["award_forms"][:200], "holds_credential": "", "credential_names": "", "note": ""})
    return md_table(["catalog", "non-candidate pages (excl. login)", "sample n", "sample by kind",
                     "95% upper bound if 0 misses", "if 1 miss", "if 2 misses"], table), rows


def write_csv(name: str, rows: list[dict]) -> None:
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    pages, hits = load()
    parts = ["# Generated tables (analyze.py)\n"]
    parts += ["## Totals per catalog\n", totals(pages), "\n## Candidate reasons\n", reasons(pages),
              "\n## Pages with >=1 hit per lexicon family\n", families(pages, hits),
              "\n## Top specific award forms per catalog (own content of every page)\n", top_forms(hits),
              "\n## Award forms in program-page names\n", title_forms(pages, hits)]
    mt, mlist = multi(pages, hits)
    parts += ["\n## Pages holding more than one credential\n", mt]
    write_csv("multi_credential_pages.csv", mlist)
    rt, rnamed, rh = rare(hits)
    parts += ["\n## Rare subtypes: pages / hits\n", rt, "\n### Named certifications and licences (distinct, count)\n", rnamed]
    write_csv("rare_hits.csv", [{k: h[k] for k in ("catalog", "family", "kind", "candidate", "text", "url", "quote")} for h in rh])
    npc = [p for p in pages if p["candidate"] == "1" and p["kind"] != "program"]
    write_csv("non_program_candidates.csv", [{k: p[k] for k in ("catalog", "kind", "candidate_reasons", "url", "name",
                                                                "named_awards_in_headings", "award_statement")} for p in npc])
    ct, crows = coverage(pages)
    parts += ["\n## Coverage against each catalog's own program listing\n", ct]
    write_csv("coverage.csv", crows)
    st, srows = sample(pages)
    parts += [f"\n## Miss sample (seed {SEED}, {CONF:.0%} confidence, max miss rate {MAX_MISS:.0%})\n", st]
    write_csv("miss-sample.csv", srows)
    (OUT / "tables.md").write_text("\n".join(parts) + "\n")
    print((OUT / "tables.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
