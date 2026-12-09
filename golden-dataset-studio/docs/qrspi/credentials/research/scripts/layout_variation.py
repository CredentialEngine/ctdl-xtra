"""Step B: how different are credential page layouts across subtypes, within a catalog and across catalogs?

Run from golden-dataset-studio/ (numpy is not a project dependency, so it is added for this run only):

    uv run --with numpy python docs/qrspi/credentials/research/scripts/layout_variation.py

Reads   research/credentials-draft.csv (Step A) and the saved HTML under ~/review-ui-v3-data/ (read-only).
Writes  research/layout/pages.csv            one row per page used: catalog, url, kind, subtype, family, group
        research/layout/locators.csv         where each of the 8 properties is printed on each credential page
        research/layout/pair_summary.csv     mean / median Jaccard per comparison type (structure and headings)
        research/layout/by_catalog.csv       per catalog: within-subtype vs across-subtype vs other catalogs
        research/layout/group_matrix.csv     mean structural Jaccard between (catalog, subtype) groups
        research/layout/agreement.csv        property location agreement per catalog x property x subtype

Pages used. A "credential page" is a candidate page with exactly one credential row in credentials-draft.csv
whose name comes from the page itself (name / heading / statement / paragraph / url), so the page layout is that
credential's layout. Section rows (one credential per heading of a department page) are left out. Two reference
groups, labelled as such and never mixed into the credential numbers, give the scale:
  minor/emphasis  program pages that are not credentials (same catalog, same platform, "not a credential")
  course          a seeded sample of up to 40 non-candidate Course pages per catalog (a different class)

Features of the page's own content (the catalog's content root minus nav/header/footer/aside/breadcrumbs, the
same cleaning as sweep.py):
  structure  the set of depth-3 tag paths: for every element, "<grandparent>><parent>><element>", each written
             tag#id.class (ids and classes with digits dropped; even/odd/firstrow/lastrow dropped; pure text
             formatting tags b/i/em/strong/span/br/sup/sub dropped)
  headings   the set of h1-h6 labels, lower-cased, with award words (B.S., Certificate of Achievement, ...),
             the page's own field words and digits removed: "Program Requirements - M.S." -> "program requirements"
Similarity of two pages = Jaccard (shared / union) of those sets.

Property locators (where a rule would read each of the 8 Phase 1 properties):
  Name, Credential Type     the element the credential's name / award words were read from (title selector, a
                            heading, a sentence, or the URL)
  Description               the first text block of >= 100 characters, written as its element path plus the
                            heading it sits under
  External Identifier       an element printing "<Major|Minor|Certificate|Program> Code", else "not printed"
  Life Cycle Status         an element printing inactive / suspended / discontinued / not accepting ..., else
                            "not printed" (the rule then defaults to Active)
  Language                  html[lang] when the page declares it, else "not printed"
  Subject Webpage           the page URL (no element: the same for every page)
  In Catalog                the catalog's URL (no element: the same for every page of a catalog)
"""

from __future__ import annotations

import csv
import random
import re
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sweep  # noqa: E402
from credentials_draft import awards_in  # noqa: E402

from golden_datasets.engine import parse, select, select_one  # noqa: E402

OUT = HERE.parent / "layout"
SEED = 20261207
CATS = ["avc", "ccsf", "marshall", "ualr", "wvu", "uark"]
INLINE = {"b", "i", "em", "strong", "span", "br", "sup", "sub", "u", "font", "small", "wbr", "abbr"}
STATE = {"even", "odd", "firstrow", "lastrow", "active", "show", "open", "collapsed", "in"}
BLOCKS = {"p", "div", "li", "td", "dd", "section", "article", "blockquote"}
LIFECYCLE = re.compile(r"\b(?:inactive|suspended|discontinued|no longer (?:accepting|admitting|offered)"
                       r"|not (?:currently )?accepting (?:new )?(?:applicants|students|applications)"
                       r"|teach[- ]out|being phased out|moratorium)\b", re.I)
IDENT = re.compile(r"\b(?:major|minor|certificate|program|degree|plan) code\b\s*(?:[-:–]|is\b)", re.I)

FAMILY = {
    "Certificate": "Certificate", "CertificateOfCompletion": "Certificate", "ProficiencyCertificate": "Certificate",
    "PostBaccalaureateCertificate": "Certificate", "PostMasterCertificate": "Certificate",
    "ApprenticeshipCertificate": "Certificate", "ProfessionalCertificate": "Certificate",
    "AcademicCertificate": "Certificate",
    "AssociateDegree": "Associate", "AssociateOfArtsDegree": "Associate", "AssociateOfScienceDegree": "Associate",
    "AssociateOfAppliedScienceDegree": "Associate",
    "BachelorDegree": "Bachelor", "BachelorOfArtsDegree": "Bachelor", "BachelorOfScienceDegree": "Bachelor",
    "MasterDegree": "Master", "MasterOfArtsDegree": "Master", "MasterOfScienceDegree": "Master",
    "DoctoralDegree": "Doctoral", "ResearchDoctorate": "Doctoral", "ProfessionalDoctorate": "Doctoral",
    "SpecialistDegree": "Specialist", "Degree": "Degree (level not named)",
    "Certification": "Certification", "License": "License", "Badge": "Badge", "Diploma": "Diploma",
    "SecondarySchoolDiploma": "Diploma", "GeneralEducationDevelopment": "Diploma", "MicroCredential": "Micro",
}


# --- page features ---------------------------------------------------------------------------------------------------
def tok(el) -> str:
    t = el.tag
    i = el.get("id") or ""
    if i and not re.search(r"\d", i):
        t += "#" + i
    cls = sorted(c for c in (el.get("class") or "").split() if not re.search(r"\d", c) and c not in STATE)
    return t + "".join("." + c for c in cls)


def own_root(doc, cfg):
    roots = select(doc, cfg["root"], True)
    root = deepcopy(roots[0] if roots else doc.find(".//body"))
    for el in select(root, sweep.FURNITURE + ", #gateway-toolbar-container"):
        if el.getparent() is not None:
            el.drop_tree()
    for el in list(root.iter()):
        if not isinstance(el.tag, str) and el.getparent() is not None:  # comments
            el.getparent().remove(el)
    return root


def structure(root) -> set[str]:
    out = set()
    for el in root.iter():
        if not isinstance(el.tag, str) or el.tag in INLINE or el.tag in ("script", "style"):
            continue
        chain = [tok(el)]
        p = el.getparent()
        while p is not None and len(chain) < 3:
            if p.tag not in INLINE:
                chain.append(tok(p))
            p = p.getparent()
        out.add(">".join(reversed(chain)))
    return out


def norm_heading(text: str, field_words: set[str]) -> str:
    t = text
    for h in sorted(awards_in(t), key=lambda h: -h["start"]):
        t = t[:h["start"]] + " " + t[h["end"]:]
    words = [w for w in re.findall(r"[a-z]+", t.lower()) if w not in field_words and len(w) > 1]
    return " ".join(words)


def headings(root, name: str) -> set[str]:
    field = {w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 3}
    out = set()
    for el in select(root, "h1, h2, h3, h4, h5, h6"):
        n = norm_heading(" ".join(sweep.text_of(el).split()), field)
        if n:
            out.add(n)
    return out


def path_sig(el, root) -> str:
    """'<parent> > <element>' (tags with stable ids / classes), the CSS-selector-ish shape a rule would use."""
    p = el.getparent()
    while p is not None and p.tag in INLINE:
        p = p.getparent()
    return (tok(p) + " > " if p is not None and p is not root else "root > ") + tok(el)


def loose_sig(el, root) -> str:
    """The section a value sits in: the nearest ancestor with a stable id (the tab / container), plus the tag."""
    for a in [el, *el.iterancestors()]:
        i = a.get("id") or ""
        if i and not re.search(r"\d", i):
            return f"#{i} {el.tag}"
        if a is root:
            break
    return f"root {el.tag}"


def preceding_heading(el, root, field) -> str:
    last = ""
    for e in root.iter():
        if e is el:
            return last
        if isinstance(e.tag, str) and re.fullmatch(r"h[1-6]", e.tag):
            last = norm_heading(" ".join(sweep.text_of(e).split()), field)
    return last


def leaf_block(el) -> bool:
    return not any(isinstance(c.tag, str) and c.tag in BLOCKS | {"table", "ul", "ol"} for c in el.iterdescendants())


def in_list_or_data_table(el) -> bool:
    """A list item or a cell of a data table (> 5 rows) is not a description. A layout table (UALR wraps the
    whole page in one) and a wrapper <ol> (CCSF's multipane list) are not data."""
    for a in el.iterancestors():
        if a.tag == "li":
            return True
        if a.tag == "table" and len(a.findall(".//tr")) > 5:
            return True
    return False


def find_text(root, pattern: re.Pattern):
    best = None
    for el in root.iter():
        if not isinstance(el.tag, str) or el.tag in INLINE:
            continue
        if pattern.search(" ".join(sweep.text_of(el).split())):
            best = el  # keep descending: the deepest element that still holds the text
    return best


def title_selector(doc, cfg) -> str:
    for sel in cfg["title"]:
        el = select_one(doc, sel, True)
        if el is not None and sweep.text_of(el).strip():
            return sel
    return "title"


def locators(doc, root, cfg, cred: dict) -> tuple[dict[str, str], dict[str, str]]:
    """(strict, loose) locator signature per property.

    strict  the element path a CSS rule would select ("div#textcontainer > p under 'program description'")
    loose   what a forgiving rule needs: the tab / container the value sits in, or for a label-anchored value
            (identifier, status) only whether it is printed at all, since a text rule ("... Code - X") finds it
            wherever it is"""
    name_sel = title_selector(doc, cfg)
    field = {w for w in re.findall(r"[a-z]+", cred["name"].lower()) if len(w) > 3}
    src = cred["source"]
    if src == "heading":
        heads = select(root, "h1, h2, h3, h4, h5, h6")
        el = next((e for e in heads if " ".join(sweep.text_of(e).split()) == cred["name"]), None)
        name_s = (path_sig(el, root) + (":first-heading" if heads and heads[0] is el else "")) if el is not None \
            else "heading"
        name_l = ("heading in " + loose_sig(el, root)) if el is not None else "heading"
        type_s, type_l = "in name: " + name_s, "in the credential's name"
    else:
        name_s = name_l = name_sel
        if src == "name":
            type_s, type_l = "in name: " + name_sel, "in the credential's name"
        elif src == "url":
            type_s = type_l = "URL folder only"
        else:
            el = find_text(root, re.compile(re.escape(cred["award_text"]), re.I)) if cred["award_text"] else None
            type_s = ("in a sentence: " + path_sig(el, root)) if el is not None else "in a sentence"
            type_l = "in a sentence"
    desc_s = desc_l = "not printed"
    for el in root.iter():
        if isinstance(el.tag, str) and el.tag in BLOCKS and leaf_block(el):
            t = " ".join(sweep.text_of(el).split())
            if len(t) >= 100 and not in_list_or_data_table(el):
                h = preceding_heading(el, root, field)
                desc_s = path_sig(el, root) + (f" under '{h}'" if h else " (before any heading)")
                desc_l = loose_sig(el, root)
                break
    el = find_text(root, IDENT)
    ident_s = ("printed: " + path_sig(el, root)) if el is not None else "not printed"
    ident_l = "printed (label '... Code')" if el is not None else "not printed"
    el = find_text(root, LIFECYCLE)
    life_s = ("printed: " + path_sig(el, root)) if el is not None else "not printed (default Active)"
    life_l = "printed" if el is not None else "not printed (default Active)"
    html = doc.getroottree().getroot()
    lang = "html[lang]" if html.get("lang") else "not printed"
    const = {"Subject Webpage": "page URL", "In Catalog": "catalog URL (constant)", "Language": lang}
    strict = {"Name": name_s, "Description": desc_s, "Credential Type": type_s, "External Identifier": ident_s,
              "Life Cycle Status": life_s, **const}
    loose = {"Name": name_l, "Description": desc_l, "Credential Type": type_l, "External Identifier": ident_l,
             "Life Cycle Status": life_l, **const}
    return strict, loose


PROPS = ["Name", "Description", "Credential Type", "External Identifier", "Subject Webpage", "In Catalog",
         "Life Cycle Status", "Language"]


# --- page selection ----------------------------------------------------------------------------------------------------
def select_pages() -> list[dict]:
    rows = list(csv.DictReader(open(HERE.parent / "credentials-draft.csv", newline="")))
    by_url = defaultdict(list)
    for r in rows:
        by_url[(r["catalog"], r["url"])].append(r)
    out = []
    for (cat, url), rs in by_url.items():
        creds = [r for r in rs if r["subtype"].startswith("ceterms:")]
        parts = [r for r in rs if r["subtype"].startswith("not_credential")]
        if len(creds) == 1 and not parts and creds[0]["source"] != "section":
            c = creds[0]
            st = c["subtype"].split(":")[1]
            out.append({**c, "group": "credential", "subtype_short": st, "family": FAMILY.get(st, st)})
        elif not creds and len(parts) == 1 and parts[0]["page_kind"] == "program":
            out.append({**parts[0], "group": "minor/emphasis", "subtype_short": "minor/emphasis",
                        "family": "minor/emphasis"})
    pages = {(p["catalog"], p["url"]): p for p in csv.DictReader(open(HERE.parent / "pages.csv", newline=""))}
    rnd = random.Random(SEED)
    for cat in CATS:
        courses = sorted(k for k, p in pages.items() if k[0] == cat and p["kind"] == "course" and p["candidate"] == "0")
        for k in sorted(rnd.sample(courses, min(40, len(courses)))):
            p = pages[k]
            out.append({"catalog": cat, "url": k[1], "stem": p["stem"], "name": p["name"], "award_text": "",
                        "subtype": "", "source": "", "page_kind": "course", "group": "course",
                        "subtype_short": "course (reference)", "family": "course (reference)"})
    return out


def section(cat: str, url: str) -> str:
    """The part of a catalog with its own template family: graduate vs undergraduate catalog, or WVU campus."""
    if cat == "marshall":
        return "graduate" if "/graduate/" in url else "undergraduate"
    if cat == "ualr":
        m = re.search(r"catoid=(\d+)", url)
        return {"42": "graduate", "43": "undergraduate", "44": "law"}.get(m.group(1) if m else "", "other")
    if cat == "wvu":
        return url.split("/")[3]
    return "all"


# --- similarity ------------------------------------------------------------------------------------------------------
def jaccard_matrix(sets: list[set[str]]) -> np.ndarray:
    vocab = {s: i for i, s in enumerate(sorted(set().union(*sets)))}
    x = np.zeros((len(sets), len(vocab)), dtype=np.float32)
    for i, s in enumerate(sets):
        x[i, [vocab[t] for t in s]] = 1
    inter = x @ x.T
    size = x.sum(1)
    union = size[:, None] + size[None, :] - inter
    with np.errstate(invalid="ignore", divide="ignore"):
        j = np.where(union > 0, inter / union, 1.0)
    return j


def pair_types(pages: list[dict], key: str) -> np.ndarray:
    """Per pair: 0 same catalog same subtype, 1 same catalog other subtype, 2 other catalog (credentials only);
    3 credential vs minor/emphasis (same catalog); 4 credential vs course (same catalog); -1 otherwise."""
    n = len(pages)
    cat = np.array([p["catalog"] for p in pages])
    grp = np.array([p["group"] for p in pages])
    st = np.array([p[key] for p in pages])
    same_cat = cat[:, None] == cat[None, :]
    cred = grp == "credential"
    both = cred[:, None] & cred[None, :]
    t = np.full((n, n), -1, dtype=np.int8)
    t[both & same_cat & (st[:, None] == st[None, :])] = 0
    t[both & same_cat & (st[:, None] != st[None, :])] = 1
    t[both & ~same_cat] = 2
    for g, code in (("minor/emphasis", 3), ("course", 4)):
        other = grp == g
        m = same_cat & ((cred[:, None] & other[None, :]) | (other[:, None] & cred[None, :]))
        t[m] = code
    np.fill_diagonal(t, -1)
    return t


TYPE_NAMES = {0: "same catalog, same subtype", 1: "same catalog, different subtype", 2: "different catalog",
              3: "same catalog, credential vs minor/emphasis page", 4: "same catalog, credential vs course page"}


def summarize(j: np.ndarray, t: np.ndarray, iu) -> list[dict]:
    out = []
    for code, label in TYPE_NAMES.items():
        v = j[iu][t[iu] == code]
        if len(v):
            out.append({"comparison": label, "pairs": len(v), "mean": round(float(v.mean()), 3),
                        "median": round(float(np.median(v)), 3), "p10": round(float(np.percentile(v, 10)), 3),
                        "p90": round(float(np.percentile(v, 90)), 3)})
    return out


def write(name: str, rows: list[dict]) -> None:
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    pages = select_pages()
    struct, heads, locs = [], [], []
    for p in pages:
        cfg = sweep.CATALOGS[p["catalog"]]
        doc = parse((sweep.DATA / cfg["folder"] / cfg["crawl"] / "pages" / f"{p['stem']}.html").read_bytes())
        root = own_root(doc, cfg)
        struct.append(structure(root))
        heads.append(headings(root, p["name"]))
        if p["group"] == "credential":
            strict, loose = locators(doc, root, cfg, p)
            locs.append({"catalog": p["catalog"], "url": p["url"], "subtype": p["subtype"], "family": p["family"],
                         "page_kind": p["page_kind"], **strict, **{f"{k} (loose)": v for k, v in loose.items()}})
    write("pages.csv", [{k: p[k] for k in ("catalog", "url", "page_kind", "group", "subtype", "family", "name")}
                        | {"section": section(p["catalog"], p["url"])}
                        | {"n_structure_paths": len(s), "n_headings": len(h)}
                        for p, s, h in zip(pages, struct, heads)])
    write("locators.csv", locs)

    n = len(pages)
    iu = np.triu_indices(n, 1)
    js, jh = jaccard_matrix(struct), jaccard_matrix(heads)
    summary = []
    for scope, keep in (("all credential pages", lambda p: True),
                        ("program pages only", lambda p: p["page_kind"] == "program" or p["group"] != "credential")):
        idx = [i for i, p in enumerate(pages) if keep(p)]
        sub = [pages[i] for i in idx]
        sj, sh = js[np.ix_(idx, idx)], jh[np.ix_(idx, idx)]
        sub_iu = np.triu_indices(len(idx), 1)
        for level in ("subtype_short", "family"):
            t = pair_types(sub, level)
            for feat, mat in (("structure", sj), ("headings", sh)):
                for r in summarize(mat, t, sub_iu):
                    summary.append({"scope": scope, "subtype_level": "subtype" if level == "subtype_short"
                                    else "family", "feature": feat, **r})
    # Same comparison inside one catalog section (graduate vs undergraduate catalog, WVU campus): does subtype
    # still matter once the section's template is held fixed?
    sect = [{**p, "catalog": p["catalog"] + "|" + section(p["catalog"], p["url"])} for p in pages]
    for level in ("subtype_short", "family"):
        t = pair_types(sect, level)
        for feat, mat in (("structure", js), ("headings", jh)):
            for r in summarize(mat, t, iu):
                if r["comparison"].startswith("same catalog, ") and "vs" not in r["comparison"]:
                    r["comparison"] = r["comparison"].replace("same catalog", "same catalog section")
                    summary.append({"scope": "all credential pages, within one catalog section",
                                    "subtype_level": "subtype" if level == "subtype_short" else "family",
                                    "feature": feat, **r})
    write("pair_summary.csv", summary)

    # per catalog, structure, subtype level, all credential pages
    t = pair_types(pages, "subtype_short")
    cat = np.array([p["catalog"] for p in pages])
    by_cat = []
    for c in CATS:
        rows_c = cat == c
        for feat, mat in (("structure", js), ("headings", jh)):
            row = {"catalog": c, "feature": feat,
                   "credential_pages": sum(1 for p in pages if p["catalog"] == c and p["group"] == "credential"),
                   "subtypes": len({p["subtype_short"] for p in pages if p["catalog"] == c and p["group"] == "credential"})}
            for code, label in (("same_subtype", 0), ("different_subtype", 1), ("other_catalogs", 2),
                                ("vs_minor_emphasis", 3), ("vs_course", 4)):
                m = (t == label) & rows_c[:, None]  # same-catalog types: both pages are in c; t is symmetric
                m = np.triu(m, 1) if label != 2 else m
                v = mat[m]
                row[f"{code}_mean"] = round(float(v.mean()), 3) if v.size else ""
                row[f"{code}_pairs"] = int(v.size)
            by_cat.append(row)
    write("by_catalog.csv", by_cat)

    # group matrix: (catalog, subtype) groups with >= 3 pages, plus the two reference groups
    groups = defaultdict(list)
    for i, p in enumerate(pages):
        groups[(p["catalog"], p["subtype_short"])].append(i)
    keys = [k for k in sorted(groups, key=lambda k: (CATS.index(k[0]), k[1] in ("minor/emphasis", "course (reference)"),
                                                         -len(groups[k]), k[1])) if len(groups[k]) >= 3]
    gm = []
    for a in keys:
        for b in keys:
            ia, ib = groups[a], groups[b]
            sub = js[np.ix_(ia, ib)]
            if a == b:
                v = sub[np.triu_indices(len(ia), 1)]
            else:
                v = sub.ravel()
            gm.append({"catalog_a": a[0], "subtype_a": a[1], "n_a": len(ia), "catalog_b": b[0], "subtype_b": b[1],
                       "n_b": len(ib), "mean_structure_jaccard": round(float(v.mean()), 3),
                       "mean_heading_jaccard": round(float((jh[np.ix_(ia, ib)][np.triu_indices(len(ia), 1)]
                                                            if a == b else jh[np.ix_(ia, ib)].ravel()).mean()), 3)})
    write("group_matrix.csv", gm)

    # property location agreement: share of a catalog's credential pages whose locator equals the catalog's most
    # common one, overall and per subtype, for the strict and the loose signature
    agree = []
    for c in CATS:
        lc = [l for l in locs if l["catalog"] == c]
        if not lc:
            continue
        subtypes = Counter(l["subtype"] for l in lc)
        for prop in PROPS:
            for level, col in (("strict", prop), ("loose", f"{prop} (loose)")):
                modal, _ = Counter(l[col] for l in lc).most_common(1)[0]
                ok = lambda l: l[col] == modal or l[col].startswith("not printed")  # noqa: E731
                agree.append({"catalog": c, "property": prop, "level": level, "subtype": "(all)", "pages": len(lc),
                              "share_at_modal": round(sum(l[col] == modal for l in lc) / len(lc), 3),
                              "share_modal_or_absent": round(sum(map(ok, lc)) / len(lc), 3),
                              "modal_locator": modal})
                for st, k in sorted(subtypes.items(), key=lambda x: -x[1]):
                    ls = [l for l in lc if l["subtype"] == st]
                    agree.append({"catalog": c, "property": prop, "level": level, "subtype": st, "pages": k,
                                  "share_at_modal": round(sum(l[col] == modal for l in ls) / k, 3),
                                  "share_modal_or_absent": round(sum(map(ok, ls)) / k, 3),
                                  "modal_locator": modal})
    write("agreement.csv", agree)
    print(f"{n} pages ({sum(p['group'] == 'credential' for p in pages)} credential)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
