"""Step A: one draft CTDL subtype per credential mention on every candidate page (read-only).

Run from golden-dataset-studio/:

    uv run python docs/qrspi/credentials/research/scripts/credentials_draft.py

Reads   research/pages.csv (candidate pages from sweep.py) and the saved HTML under ~/review-ui-v3-data/.
        scripts/subtype_map.csv: the award pattern -> CTDL class table (review it there).
Writes  research/credentials-draft.csv, one row per credential that is the subject of a page or of a section of it.

The rule (answers-pass2.md, Q4 + Q9 b): the class comes from the credential's printed name / award words only.
Patterns in subtype_map.csv run in order over the name with masking (most specific first), so
"Certificate of Achievement" never also counts as "Certificate". A name with several award designations
("Conducting, M.M., D.M.A.", "Philosophy, B.A. and J.D.") gives one row per award. Minors, emphases, concentrations,
tracks, specializations and endorsements are not CTDL credentials: they get `not_credential:<part>` rows, counted
but excluded downstream. Nothing is derived from unit counts.

Where the name is read from (first that holds award words; `source` column):
  name        the page name (the catalog's title selector, as the Studio uses)
  heading     one of the first six headings of the page's own content (WVU prints "Graduate Certificate in
              Applied Biostatistics" in an h2 under an h1 "Applied Biostatistics")
  section     department / other / course pages: each heading that names an award with its field ("M.A. in
              English") is a section about one credential
  statement   a course page that says the learner earns / receives a certificate, certification, ... (S4/S5)
  paragraph   the first paragraph of the page (low confidence)
  url         the URL folder only (WVU /minors/, /graduatecertificates/; low confidence)
If nothing names an award the subtype is `unclear` (a human decides), never plain Credential and never blank.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sweep  # noqa: E402

from golden_datasets.engine import parse, select  # noqa: E402

OUT = HERE.parent
PART = re.compile(r"\b(minor|emphas[ie]s|concentration|track|specialization|endorsement)s?\b", re.I)
PART_NAME = {"minor": "minor", "emphasis": "emphasis", "emphases": "emphasis", "concentration": "concentration",
             "track": "track", "specialization": "specialization", "endorsement": "endorsement"}
PAREN = re.compile(r"\s*\([^)]*\)")
HEAD_SEL = "h1, h2, h3, h4, h5, h6"


def load_map() -> list[dict]:
    rows = list(csv.DictReader(open(HERE / "subtype_map.csv", newline="")))
    for r in rows:
        r["re"] = re.compile(r["pattern"], 0 if r["case"] == "s" else re.I)
    return rows


MAP = load_map()
GENERIC = {"degree_word", "grad_degree", "d_other"}


def awards_in(text: str) -> list[dict]:
    """Every award designation in `text`, in reading order, masking spans already taken."""
    taken = list(text)
    hits = []
    for m_row in MAP:
        for m in m_row["re"].finditer("".join(taken)):
            s, e = m.span()
            if e <= s:
                continue
            hits.append({"text": " ".join(m.group(0).split()), "subtype": m_row["subtype"], "rule": m_row["id"],
                         "confidence": m_row["confidence"], "start": s, "end": e})
            taken[s:e] = "\u0000" * (e - s)
    hits = sorted(hits, key=lambda h: h["start"])
    # Generic rows only stand alone: "Dual Degree: M.D. and M.S." is an M.D. and an M.S., not also a Degree.
    if any(h["rule"] not in GENERIC for h in hits):
        hits = [h for h in hits if h["rule"] not in GENERIC]
    # Licensure attached to a degree is part of the degree's name ("... with Education Licensure, B.A.").
    if any(re.search("Degree|Doctorate", h["subtype"]) for h in hits):
        hits = [h for h in hits if h["rule"] != "license"]
    return hits


def classify_name(name: str) -> tuple[list[dict], str | None]:
    """(credential awards, program part) for one printed name.

    Parentheticals are dropped first ("Military Science, Emphasis (Regents Bachelor of Arts)" is an emphasis).
    A program part word after the last award, or "<part> in <award>", makes the name a program part, not a
    credential ("Biology, B.S. - Forensic Chemistry emphasis", "Early Childhood Education, Emphasis in M.A.").
    A part word before the award keeps the award ("Biology, General Biology Concentration, B.S." is a B.S.)."""
    core = PAREN.sub("", name)
    hits = awards_in(core)
    parts = list(PART.finditer(core))
    if not parts:
        return hits, None
    part = PART_NAME[parts[-1].group(1).lower()]
    if not hits:
        return [], part
    last_award_end = max(h["end"] for h in hits)
    for p in parts:
        # "<part> in <award>" / "Area of Emphasis for the M.S. in ..." is a part of that award
        link = re.match(r"\s+(?:in|for|within)\s+(?:the\s+|an?\s+)?", core[p.end():], re.I)
        if p.start() > last_award_end - 1 or link and any(h["start"] == p.end() + link.end() for h in hits):
            return [], part
    for h in hits:
        h["confidence"] = "low"
        h["rule"] += "+part_before_award"
    return hits, None


def first_headings(root, n: int = 6) -> list[str]:
    out = []
    for el in select(root, HEAD_SEL):
        t = " ".join(sweep.text_of(el).split())
        if t:
            out.append(t)
        if len(out) >= n:
            break
    return out


def first_paragraph(root) -> str:
    for el in root.iter("p"):
        t = " ".join(sweep.text_of(el).split())
        if len(t) >= 40:
            return t
    return ""


def url_folder(cat: str, url: str) -> tuple[str, str] | None:
    if cat == "wvu":
        if "/minors/" in url:
            return "minor", ""
        if re.search(r"/(?:graduatecertificates|undergraduatecertificate|certificates)/", url):
            return "", "ceterms:Certificate"
    return None


def row(cat, url, kind, name, award, source, part=None, subtype=None, rule=None, conf=None):
    if part:
        return {"catalog": cat, "url": url, "name": name, "award_text": award, "subtype": f"not_credential:{part}",
                "rule_matched": rule or f"part:{part}", "confidence": conf or ("high" if source == "name" else "low"),
                "source": source, "page_kind": kind}
    return {"catalog": cat, "url": url, "name": name, "award_text": award, "subtype": subtype, "rule_matched": rule,
            "confidence": conf, "source": source, "page_kind": kind}


def from_hits(cat, url, kind, name, hits, source):
    out = []
    seen = set()
    for h in hits:
        # one name printing one award twice ("Bachelor of Science in Nursing, B.S.N.") is one credential
        key = h["subtype"]
        if key in seen:
            continue
        seen.add(key)
        conf = h["confidence"] if source in ("name", "section") else "low"
        out.append(row(cat, url, kind, name, h["text"], source, subtype=h["subtype"], rule=h["rule"], conf=conf))
    return out


def credentials_on_page(cat: str, url: str, kind: str, doc, cfg) -> list[dict]:
    name, text, heads, _ = sweep.page_content(doc, cfg)
    roots = select(doc, cfg["root"], True)
    root = roots[0] if roots else doc
    # 1. the page name
    hits, part = classify_name(name)
    if hits:
        return from_hits(cat, url, kind, name, hits, "name")
    if part:
        return [row(cat, url, kind, name, PART.search(PAREN.sub("", name)).group(0), "name", part=part)]
    # 2. sections: department / other / course pages, one row per heading that names an award with its field
    if kind != "program":
        out, seen = [], set()
        for line in heads.split("\n"):
            for award in sweep.named_awards(line):
                h, p = classify_name(award)
                field = re.sub(r"\b(?:graduate|undergraduate|submit|technical|professional|advanced|the|for|in|of|and)\b",
                               "", award[:h[0]["start"]] + award[h[0]["end"]:] if h else "", flags=re.I)
                if not h or h[0]["rule"] != "certified" and not re.search(r"[A-Za-z]{2,}", field):  # a bare "Graduate Certificate" names no credential
                    continue
                k = (h[0]["subtype"], re.sub(r"\W+", " ", award.lower()).strip())
                if k in seen:
                    continue
                seen.add(k)
                out += from_hits(cat, url, kind, award, h[:1], "section")
        if out:
            return out
        # 3. course pages: the award the learner is given
        stmts = sweep.award_statements(text) + [(m.start(), sweep.quote(text, m.start(), m.end(), 40))
                                                for m in sweep.SELF_CERT.finditer(text)]
        for _, q in stmts:
            h = [x for x in awards_in(q) if x["subtype"] != "ceterms:Degree"
                 and not re.match(r"\s*credit", q[x["end"]:])]  # "earn course and certificate credit"
            if h:
                return from_hits(cat, url, kind, name, h[:1], "statement")
    # 4. the first headings of the page's own content
    for line in first_headings(root):
        if line == name:
            continue
        h, p = classify_name(line)
        if h:
            return from_hits(cat, url, kind, line, h[:1], "heading")
        if p:
            return [row(cat, url, kind, name, PART.search(line).group(0), "heading", part=p, conf="high")]
    # 5. the URL folder
    uf = url_folder(cat, url)
    if uf:
        part, st = uf
        if part:
            return [row(cat, url, kind, name, "", "url", part=part, rule="url_folder", conf="low")]
        return [row(cat, url, kind, name, "", "url", subtype=st, rule="url_folder", conf="low")]
    # 6. the first paragraph
    h, p = classify_name(first_paragraph(root))
    if h:
        return from_hits(cat, url, kind, name, h[:1], "paragraph")
    return [row(cat, url, kind, name, "", "none", subtype="unclear", rule="no_award_words", conf="low")]


def main() -> int:
    pages = [r for r in csv.DictReader(open(OUT / "pages.csv", newline="")) if r["candidate"] == "1"]
    out = []
    for p in pages:
        cfg = sweep.CATALOGS[p["catalog"]]
        doc = parse((sweep.DATA / cfg["folder"] / cfg["crawl"] / "pages" / f"{p['stem']}.html").read_bytes())
        rows = credentials_on_page(p["catalog"], p["url"], p["kind"], doc, cfg)
        for i, r in enumerate(rows):
            r["record_index_on_page"] = i
            r["stem"] = p["stem"]
            out.append(r)
    cols = ["catalog", "url", "record_index_on_page", "name", "award_text", "subtype", "rule_matched", "confidence",
            "source", "page_kind", "stem"]
    with open(OUT / "credentials-draft.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows({c: r[c] for c in cols} for r in out)
    print(len(pages), "pages ->", len(out), "rows", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
