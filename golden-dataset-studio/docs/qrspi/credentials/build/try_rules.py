"""Run a draft Credential rule set over one catalog's crawl with the Studio's own engine, and score it against the
research labels (research/credentials-draft.csv: Claude's blind-audited labels, 96.2% agreement).

    uv run python docs/qrspi/credentials/build/try_rules.py wvu            # rules/wvu.json
    uv run python docs/qrspi/credentials/build/try_rules.py wvu --show 15  # and list misses / extras

Reads   rules/<catalog>.json (the rule-draft format: {"catalog", "settings"?, "rules": [...]}),
        the local crawl mirror ~/review-ui-v3-data/xtra-cli-output/<folder>/<crawl>/pages/,
        research/pages.csv (one row per distinct page: which saved file to read) and research/credentials-draft.csv.
Writes  out/<catalog>-records.csv (one row per record) and out/<catalog>-score.json. Nothing else.

What "right" means here. The labels hold one row per credential named on a page (minors and emphases are labelled
`not_credential:*`). A record is paired with a label on the same page by name (normalized, else by award text).
- page recall     label pages (with >= 1 credential) that got >= 1 record
- page precision  pages with records that hold a labelled credential
- record recall   labelled credentials paired with a record
- type exact      paired records whose Credential Type equals the label
- type ok         ... equals it or is one of its CTDL parents (the "most generic subtype" fallback)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from golden_datasets.engine import run_page

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent / "research"
MIRROR = Path.home() / "review-ui-v3-data" / "xtra-cli-output"
FOLDERS = {
    "avc": ("avc-elumenapp-com-catalog-2026-27-welcome", "2026-10-12T20-59-13Z"),
    "ccsf": ("ccsf-curricunet-com-catalog", "2026-10-01T16-02-34Z"),
    "marshall": ("catalog-marshall-edu", "2026-10-20T13-18-30Z"),
    "ualr": ("catalog-ualr-edu", "2026-10-18T21-05-00Z"),
    "wvu": ("catalog-wvu-edu", "2026-10-20T13-19-46Z"),
    "uark": ("training-uark-edu-portal-training", "2026-10-22T21-04-51Z"),
}
csv.field_size_limit(sys.maxsize)

# CTDL parents, for "type ok" (a label's ancestors that a generic fallback may give instead).
PARENT = {}
for parent, kids in {
    "Credential": "Badge Certificate Certification Degree Diploma License MicroCredential QualityAssuranceCredential",
    "Badge": "DigitalBadge OpenBadge",
    "Certificate": "AcademicCertificate CertificateOfCompletion CertificateOfParticipation ProfessionalCertificate "
                   "ProficiencyCertificate WorkBasedLearningCertificate",
    "AcademicCertificate": "BasicTechnicalCertificate GeneralEducationLevel1Certificate GeneralEducationLevel2Certificate "
                           "HigherEducationLevel1Certificate HigherEducationLevel2Certificate PostBaccalaureateCertificate "
                           "PostMasterCertificate SecondaryEducationCertificate TechnicalLevel1Certificate "
                           "TechnicalLevel2Certificate TechnicalLevel3Certificate",
    "WorkBasedLearningCertificate": "ApprenticeshipCertificate JourneymanCertificate MasterCertificate "
                                    "PreApprenticeshipCertificate",
    "Degree": "AssociateDegree BachelorDegree DoctoralDegree MasterDegree SpecialistDegree",
    "AssociateDegree": "AssociateOfAppliedArtsDegree AssociateOfAppliedScienceDegree AssociateOfArtsDegree "
                       "AssociateOfScienceDegree",
    "BachelorDegree": "BachelorOfArtsDegree BachelorOfScienceDegree",
    "DoctoralDegree": "ProfessionalDoctorate ResearchDoctorate",
    "MasterDegree": "MasterOfArtsDegree MasterOfScienceDegree",
    "Diploma": "GeneralEducationDevelopment SecondarySchoolDiploma",
}.items():
    for k in kids.split():
        PARENT[f"ceterms:{k}"] = f"ceterms:{parent}"


def ancestors(t: str) -> list[str]:
    out = []
    while t in PARENT:
        t = PARENT[t]
        out.append(t)
    return out


def norm(s: str) -> str:
    s = (s or "").lower().replace("&", "and")
    s = re.sub(r"[‐-―]", "-", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def load_rules(path: Path) -> tuple[dict, dict]:
    doc = json.loads(path.read_text())
    rules = {}
    for r in doc["rules"]:
        rules[r["rule_id"]] = {**r, "version": r.get("version", 1)}
    settings = {"content_root": "body", **doc.get("settings", {})}
    return rules, settings


def pages_of(cat: str) -> list[dict]:
    return [r for r in csv.DictReader(open(RESEARCH / "pages.csv")) if r["catalog"] == cat]


def run(cat: str, rules: dict, settings: dict) -> list[dict]:
    folder, crawl = FOLDERS[cat]
    pages_dir = MIRROR / folder / crawl / "pages"
    props = [rid for rid, r in rules.items() if r["kind"] == "property"]
    locators = [rid for rid, r in rules.items() if r["kind"] == "locator"]
    need = {"labels": True, "matched": None, "locators": locators, "properties": props, "page_facts": False}
    records = []
    for p in pages_of(cat):
        html = (pages_dir / f"{p['stem']}.html").read_bytes()
        meta = json.loads((pages_dir / f"{p['stem']}.meta.json").read_text())
        real_url = meta.get("url") or meta.get("final_url") or p["url"]  # what the Studio sees, not the normalized URL
        out = run_page(p["stem"], real_url, html, rules, settings, need)
        vals: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for m in out["matches"]:
            if m["status"] == "found":
                vals[m["occurrence_key"]][m["rule_id"]].append(m["value"])
        for o in out["occurrences"]:
            v = vals[o["occurrence_key"]]
            rec = {"catalog": cat, "url": p["url"], "stem": p["stem"], "page_kind": p["kind"],
                   "page_rule": o["page_rule_id"], "locator": o["locator_rule_id"], "index": o["locator_index"],
                   "external_id": o["record_external_identifier"] or ""}
            for rid in props:
                short = rid.split("-", 1)[1] if rid.startswith("credential-") else rid
                rec[short] = " | ".join(v.get(rid, []))
            records.append(rec)
    return records


def score(cat: str, records: list[dict], show: int) -> dict:
    labels = [r for r in csv.DictReader(open(RESEARCH / "credentials-draft.csv")) if r["catalog"] == cat]
    creds = [r for r in labels if r["subtype"].startswith("ceterms:")]
    not_creds_urls = {r["url"] for r in labels if r["subtype"].startswith("not_credential")} - {r["url"] for r in creds}
    by_url_label = defaultdict(list)
    for r in creds:
        by_url_label[r["url"]].append(r)
    by_url_rec = defaultdict(list)
    for r in records:
        by_url_rec[r["url"]].append(r)

    paired, type_exact, type_ok, wrong_types, missed, name_exact = 0, 0, 0, [], [], 0
    for url, labs in by_url_label.items():
        recs = list(by_url_rec.get(url, []))
        for lab in labs:
            ln = norm(lab["name"])
            best = None
            for rec in recs:
                rn = norm(rec.get("name", ""))
                if rn and (rn == ln or ln in rn or rn in ln):
                    best = rec
                    break
            if best is None and len(labs) == 1 and len(recs) == 1:
                best = recs[0]  # one credential, one record: the same thing
            if best is None:
                missed.append(lab)
                continue
            recs.remove(best)
            paired += 1
            name_exact += norm(best.get("name", "")) == ln
            t = best.get("type", "")
            if t == lab["subtype"]:
                type_exact += 1
                type_ok += 1
            elif t and t in ancestors(lab["subtype"]):
                type_ok += 1
            else:
                wrong_types.append((lab["subtype"], t or "(blank)", lab["name"], url))

    rec_urls = set(by_url_rec)
    label_urls = set(by_url_label)
    extra_urls = sorted(rec_urls - label_urls)
    extra_on_minor = [u for u in extra_urls if u in not_creds_urls]
    out = {
        "catalog": cat, "records": len(records), "pages_with_records": len(rec_urls),
        "label_credentials": len(creds), "label_pages": len(label_urls),
        "page_recall": round(len(rec_urls & label_urls) / max(1, len(label_urls)), 3),
        "page_precision": round(len(rec_urls & label_urls) / max(1, len(rec_urls)), 3),
        "record_recall": round(paired / max(1, len(creds)), 3),
        "name_exact": round(name_exact / max(1, paired), 3),
        "type_exact": round(type_exact / max(1, paired), 3),
        "type_ok": round(type_ok / max(1, paired), 3),
        # a credential named on a college page that also has its own page is found there: not really missed
        "missed": len(missed),
        "missed_not_found_elsewhere": sum(1 for lab in missed if not any(
            (rn := norm(r.get("name", ""))) and (rn == norm(lab["name"]) or norm(lab["name"]) in rn)
            for r in records)),
        "page_recall_by_kind": {
            k: f"{sum(1 for u in label_urls if by_url_label[u][0]['page_kind'] == k and u in rec_urls)}/"
               f"{sum(1 for u in label_urls if by_url_label[u][0]['page_kind'] == k)}"
            for k in sorted({by_url_label[u][0]["page_kind"] for u in label_urls})},
        "extra_pages": len(extra_urls), "extra_pages_minor_or_emphasis": len(extra_on_minor),
        "type_blank": sum(1 for r in records if not r.get("type")),
        "records_by_type": dict(Counter(r.get("type") or "(blank)" for r in records).most_common()),
        "wrong_types": dict(Counter(f"{a} -> {b}" for a, b, _, _ in wrong_types).most_common(20)),
    }
    if show:
        print(f"\n-- missed credentials ({len(missed)}):")
        for lab in missed[:show]:
            print(f"   {lab['subtype']:<40} {lab['name'][:60]:<60} {lab['url']}")
        print(f"\n-- wrong types ({len(wrong_types)}):")
        for a, b, n, u in wrong_types[:show]:
            print(f"   {a} -> {b}   {n[:60]}   {u}")
        print(f"\n-- pages with records but no labelled credential ({len(extra_urls)}; {len(extra_on_minor)} are "
              f"minor/emphasis pages):")
        for u in extra_urls[:show]:
            names = "; ".join(r.get("name", "")[:50] for r in by_url_rec[u][:3])
            print(f"   {u}   [{names}]")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("catalog", choices=sorted(FOLDERS))
    ap.add_argument("--rules", default=None)
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    rules, settings = load_rules(Path(a.rules) if a.rules else HERE / "rules" / f"{a.catalog}.json")
    records = run(a.catalog, rules, settings)
    (HERE / "out").mkdir(exist_ok=True)
    keys = list(dict.fromkeys(k for r in records for k in r))
    with open(HERE / "out" / f"{a.catalog}-records.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(records)
    s = score(a.catalog, records, a.show)
    s["rules"] = {k: sum(1 for r in rules.values() if r["kind"] == k) for k in ("page", "locator", "property")}
    (HERE / "out" / f"{a.catalog}-score.json").write_text(json.dumps(s, indent=1) + "\n")
    print(json.dumps({k: v for k, v in s.items() if k not in ("records_by_type", "wrong_types")}, indent=None))
    print("types:", s["records_by_type"])
    print("wrong:", s["wrong_types"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
