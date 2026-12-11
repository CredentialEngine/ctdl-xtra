"""Credential page inventory: a scripted sweep of every saved page of the six Studio crawls (read-only).

Run from the repo's golden-dataset-studio folder (it reuses the Studio engine's parser and page-rule test):

    uv run python docs/qrspi/credentials/research/scripts/sweep.py

Reads   ~/review-ui-v3-data/xtra-cli-output/<catalog>/<crawl>/pages/*.html + *.meta.json
        and each crawl's latest discovery/<run>/labels.json (xtra-cli labels, joined for comparison).
Writes  research/pages.csv           one row per distinct page (http/https, trailing slash, /index.html and UALR
                                     returnto merged)
        research/award_hits.parquet  one row per award-string match (page, lexicon id, family, matched text, quote)
        research/summary.json        every count quoted in inventory.md
Nothing is written anywhere else.

Page kinds (first that applies):
  program     the Studio's own `learningprogram-page` rule for the catalog (PAGE_RULES below, copied from the live
              rulesets; UARK has no LearningProgram ruleset)
  course      the Studio's own `course-page` rule
  department  a page about one department / school / college (catalog URL pattern, DEPT below)
  index       a listing page: program lists, catalog front matter that lists awards, UARK course browse/search
  login       UARK's "Log In or Create an Account" wall (no content)
  other       everything else (policies, calendars, services, ...)

Award strings come from awards_lexicon.csv, matched against the page's own content: its name (title selector) plus
the content root with nav/header/footer/aside/breadcrumbs, scripts and HTML comments removed. Longer, more specific
lexicon entries are matched first and their spans masked, so "Certificate of Achievement" is not also counted as
"certificate".

`candidate` = the page plausibly describes one or more specific credentials. Any of these signals makes it one
(`candidate_reasons` lists the ones that fired):
  S1 program_rule     the page is a Studio program page
  S2 title_award      the page's name holds a specific award string (lexicon `specific`=1) and is not a listing name
  S3 heading_award    a department / other / course page has a *named* award (an award type with its field:
                      "Music, B.A.", "Accounting AS", "M.S. in Geology", "Medical Assisting Certificate", "Retort
                      Processing Certification", "Certified Public Accountant") in a heading (h1-h6, dt, caption,
                      legend, a bold run that is a whole line) of its own content; people's names with degrees,
                      documents (birth certificate, certificate of eligibility) and rule headings are dropped
  S4 award_statement  a course or department page says the learner earns / receives / is awarded / obtains a
                      certificate, certification, badge, micro-credential, credential, licence or diploma ("Upon
                      completion, participants receive a Certificate of Completion"); on an `other` page only when the
                      statement is about completing the offering ("upon completion", "who complete", "participants").
                      Degree words are not used here (front matter says "earn a degree" everywhere).
  S5 self_certificate a course page calls itself a certificate ("This certificate, the first in a three-certificate
                      series") or names a Certificate of Completion (UARK's course pages are sold as certificates)
login, index and people pages are never candidates (index pages are reported separately as listings).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from lxml import etree

from golden_datasets.engine import label_reason, parse, select, select_one

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
DATA = Path.home() / "review-ui-v3-data" / "xtra-cli-output"

# --- catalogs ------------------------------------------------------------------------------------------------------
# PAGE_RULES: the definitions of the Studio's page rules as published (cache of the live root, read 2026-12-07):
#   learningprogram v0001 (Marshall, UALR, CCSF), v0002 (AVC, WVU); course AVC v0032, Marshall v0017, UALR v0016,
#   CCSF v0016, UARK v0012, WVU golden-dataset-studio/rulesets v0006 (pre-class layout).
CATALOGS = {
    "avc": {
        "folder": "avc-elumenapp-com-catalog-2026-27-welcome", "crawl": "2026-10-12T20-59-13Z",
        "root": "#mainContent", "title": ["#mainContent header.header h2", "#mainContent h1", "#mainContent h2"],
        "program": {"url_regex": "/catalog/[^/]+/program/[^/?#]+$",
                    "requires_selector": "#mainContent #accordion-program-builder-rules"},
        "course": {"url_regex": "/catalog/[^/]+/course/[^/?#]+$",
                   "requires_selector": "#mainContent header.header h3"},
        "dept": r"/catalog/[^/]+/department[/,]",
        "index": r"/catalog/[^/]+/(?:pathways|programs|degrees|certificates|allprograms|allcourses|allldisciplines|divisions)|/catalog/[^/]+/?$",
    },
    "ccsf": {
        "folder": "ccsf-curricunet-com-catalog", "crawl": "2026-10-01T16-02-34Z",
        "root": "#content-body", "title": ["#content-body h2", "ol[id^=\"header-list\"] h3", "h1"],
        "program": {"url_regex": r"^(?!.*/programs/general-education/180[2-5]/)(?=.*/catalog/iq/programs/[^/]+/\d+/\d+$)",
                    "requires_selector": "h4:contains(\"Program Summary\")"},
        "course": {"url_regex": r"/catalog/iq/courses/\d+/[^/]+$",
                   "requires_selector": "#content-body .course-summary-wrapper"},
        "dept": r"^$",  # CCSF has no department pages; /programs/<area> are listings
        "index": r"/catalog/iq/(?:programs|courses)(?:/[^/]+)?/?$|/catalog/iq/programs/all-by",
    },
    "marshall": {
        "folder": "catalog-marshall-edu", "crawl": "2026-10-20T13-18-30Z",
        "root": "#contentarea", "title": ["h1.page-title", "h1"],
        "program": {"url_regex": "/programs-az/[^/]+/(?!(?:college-programs|combined-college-professional-degrees)/$)[^/]+/",
                    "forbids_selector": "#programstextcontainer, #coursestextcontainer"},
        "course": {"url_regex": "/courses-az/[^/]+/?$", "requires_selector": "div.courseblock"},
        "dept": r"/programs-az/[^/]+/",
        "index": r"/programs-az/?$|/(?:undergraduate|graduate)/?$|/courses-az/?$|azindex|az-index|catalogcontents|degree-programs-college|programs-college-department|/college-programs$|combined-college-professional-degrees$",
    },
    "ualr": {
        "folder": "catalog-ualr-edu", "crawl": "2026-10-18T21-05-00Z",
        "root": "td.block_content", "title": ["#acalog-page-title", "#course_preview_title", "h1"],
        "program": {"url_regex": r"/preview_program\.php\?(?!.*\bpoid=11030\b)", "requires_selector": "#acalog-page-title"},
        "course": {"url_regex": r"/preview_course_nopop\.php", "requires_selector": "#course_preview_title"},
        "dept": r"/preview_entity\.php",
        "index": r"/index\.php|/misc/catalog_list\.php|catalog\.ualr\.edu/$|filter%5B",
    },
    "wvu": {
        "folder": "catalog-wvu-edu", "crawl": "2026-10-20T13-19-46Z",
        "root": "#contentarea", "title": ["h1.page-title", "h1"],
        "program": {"url_regex": "^(?!.*/(?:potomacstatecollegeofwvu/liberalarts|undergraduate/cocurricularprograms"
                                 "|undergraduate/eberlycollegeofartsandsciences|undergraduate/schoolofdentistry"
                                 "|westvirginiauniversityinstituteoftechnology/schoolofbusiness)/$)",
                    "requires_selector": "table.sc_courselist"},
        "course": {"requires_selector": "div.courseblock"},
        "dept": r"^https://catalog\.wvu\.edu/(?:undergraduate|graduate|professional|potomacstatecollegeofwvu|westvirginiauniversityinstituteoftechnology)/(?:[a-z]*college[a-z]*|school[a-z]*|law|stem|liberalarts|appliedsciences|intercollegiate)(?:/|$)",
        "index": r"/(?:majors|minors|certificates|graduatecertificates|undergraduatecertificate|degrees|programs|abm)[^/]*/?$|^https://catalog\.wvu\.edu/?(?:undergraduate|graduate|professional)?/?$|programsofstudy|areasofstudy",
    },
    "uark": {
        "folder": "training-uark-edu-portal-training", "crawl": "2026-10-22T21-04-51Z",
        "root": "#content", "title": ["#content h1", "h1"],
        "program": None,
        "course": {"url_regex": "[?&]cmd=catalog&course=", "requires_selector": "#long_desc:not(:empty)",
                   "forbids_selector": "#long_desc .placeholder-wave"},
        "dept": r"^$",
        "index": r"cmd=(?:courses|search|catalog&category|programs|certificates)|[?&](?:category|keyword|funding)=|/portal/training/?$",
        "login": r"[?&]rid=|cmd=login",
    },
}

FURNITURE = ("nav, header, footer, aside, script, style, noscript, template, [role=navigation], [role=banner], "
             "[role=contentinfo], [role=complementary], [role=search], .breadcrumb, .breadcrumbs, #breadcrumb, "
             "#breadcrumbs, [aria-label=breadcrumb], .skip-link, .skiplink, #sidebar, .sidebar, #gateway-toolbar-1, "
             ".gateway-toolbar, #print-toolbar, .print-toolbar")
BLOCK = {"p", "div", "li", "ul", "ol", "tr", "td", "th", "table", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd",
         "dl", "section", "article", "br", "caption", "blockquote", "pre", "option", "summary", "details", "form",
         "fieldset", "legend", "label", "main", "body", "tbody", "thead"}
HEADINGS = "h1, h2, h3, h4, h5, h6, dt, caption, .tab_content > h2, #tabs li a, .tabs li a, .tab a, legend"
_WS = re.compile(r"[ \t\r\f\v ]+")

# A page name that lists rather than names one award (after xtra-cli's LISTING_NAME_RE / PLURAL_AWARD_RE).
LISTING_NAME = re.compile(
    r"\b(?:degrees|certificates|certifications|credentials|diplomas|badges|licenses|micro-?(?:certificates|credentials)"
    r"|programs|majors|minors|options|pathways|awards|courses|listings?|index|directory|offerings|catalogs?"
    r"|(?:fields|areas) of study|requirements)\b", re.I)
# A listing / front-matter name, which makes an otherwise unclassified page an `index` page.
INDEX_NAME = re.compile(
    r"\b(?:programs|degrees|certificates|minors|majors|a-z index|catalog contents|all courses|all disciplines"
    r"|divisions|departments|programs of study|course descriptions|browse our)\b", re.I)
# Directories of people: their degree strings are staff credentials, not offerings.
PEOPLE_NAME = re.compile(
    r"^(?:full-time )?faculty|^(?:university )?administration$|^personnel$|^classified$|^professors? emerit"
    r"|contact directory|distinguished professors|^avc leadership|board of trustees", re.I)

# S4: the learner is given an award by this offering. Degree words are left out on purpose: front matter says
# "students who earn a degree" everywhere and names no credential. "high school diploma" is an entry requirement.
_CRED_NOUN = (r"(?:certificates?|certifications?|(?:digital |open )?badges?|micro-?credentials?|microcertificates?"
              r"|credentials?|licen[cs]es?|diplomas?|CEUs?|continuing education units?)")
AWARD_STATEMENT = re.compile(
    r"\b(?:earns?|earned|earning|receives?|received|receiving|(?:is |are |be |will be )?awarded|issued?|granted"
    r"|conferred|obtain(?:s|ed)?|get)\b\W+(?:[\w'’-]+\W+){0,7}?" + _CRED_NOUN + r"\b", re.I)
# On a non-course page an award statement counts only when it is about completing this offering.
COMPLETION = re.compile(r"\b(?:upon|after|on) (?:the )?(?:successful )?complet|\bwho (?:successfully )?complete|\bparticipants\b", re.I)
# S5: a course page that calls itself a certificate ("This certificate, the first in a three-certificate series",
# "By the end of the certificate, students will") or names the Certificate of Completion it leads to.
SELF_CERT = re.compile(r"\b(?:this|the end of the) certificate\b|\b(?:two|three|four|five)-certificate series\b"
                       r"|\bcertificate in the series\b|\bcertificates? of completion\b", re.I)
# Not a candidate signal: the page prepares for a credential someone else awards (exam, state licence).
PREPARES_FOR = re.compile(
    r"\b(?:prepar(?:e|es|ed|ing|ation)|eligib(?:le|ility)|qualif(?:y|ies|ied)|sit for|review for)\b\W+(?:[\w'’-]+\W+){0,8}?"
    r"(?:certification|licen[cs]e|licensure|board|registry|national|state)\b(?:\W+[\w'’-]+){0,3}?\W+(?:exam|examination|test)s?\b"
    r"|\b(?:certification|licensure|licensing|board|registry) (?:exam|examination)s?\b", re.I)

# A named award = an award type with its field ("Music, B.A.", "Accounting AS", "B.S. in Chemistry", "Bachelor of
# Science in Nursing", "Medical Assisting Certificate", "Retort Processing Certification", "Certified Nurse Aide").
_ABBR = (r"(?:(?:A|B|M|D|Ph|Ed|Pharm|Psy|Au|Th)\.(?:[A-Z][a-z]{0,3}\.){1,4}|J\.D\.|LL\.[BMD]\."
         r"|AA-T|AS-T|AAS|AAT|AGS|AFA|AA|AS|BAS|BBA|BFA|BSN|BSW|BSE|BA|BS|MAT|MBA|MFA|MSN|MSW|MPA|MPH|MEd|MA|MS|PhD|EdD|EdS|DNP|DPT|PharmD|JD)")
_TYPE = (r"(?:" + _ABBR + r"|(?:Graduate |Undergraduate |Post-?[A-Za-z']+ |Professional |Technical |Advanced |Academic )?"
         r"Certificate(?: of [A-Z][a-z]+)?|Associate (?:of|in) [A-Z][a-z]+(?: [A-Z][a-z]+)?|Bachelor of [A-Z][a-z]+(?: [A-Z][a-z]+)?"
         r"|Master of [A-Z][a-z]+(?: [A-Z][a-z]+)?|Doctor of [A-Z][a-z]+|Diploma|Certification|Badge|License|Micro-?credential)")
_FIELD = r"[A-Z][A-Za-z&'’/()-]*(?: (?:[A-Z][A-Za-z&'’/()-]*|and|of|in|for|the|&))*"
NAMED_AWARD = re.compile(
    r"\b" + _FIELD + r"(?:\s*[,–—:]\s*|\s+-\s+|\s+)" + _TYPE + r"(?:\s+Degree)?(?![A-Za-z])"
    r"|(?<![A-Za-z])" + _TYPE + r"(?: Degree)? (?:in|of) " + _FIELD
    + r"|\bCertified(?: [A-Z][A-Za-z+-]*){1,5}")



# --- text ------------------------------------------------------------------------------------------------------------
def text_of(el) -> str:
    """Visible text with a newline at each block element; comments, scripts and styles skipped."""
    out: list[str] = []

    def walk(node):
        tag = node.tag if isinstance(node.tag, str) else None
        if tag is None:  # comment / PI / entity
            if node.tail:
                out.append(node.tail)
            return
        if tag in ("script", "style", "noscript", "template"):
            pass
        else:
            if tag in BLOCK:
                out.append("\n")
            if node.text:
                out.append(node.text)
            for child in node:
                walk(child)
            if tag in BLOCK:
                out.append("\n")
        if node.tail:
            out.append(node.tail)

    walk(el)
    lines = (_WS.sub(" ", ln).strip() for ln in "".join(out).split("\n"))
    return "\n".join(ln for ln in lines if ln)


def page_content(doc, cfg: dict) -> tuple[str, str, str, bool]:
    """(name, own text, heading text, root_found)."""
    name = ""
    for sel in cfg["title"]:
        el = select_one(doc, sel, True)
        if el is not None and text_of(el).strip():
            name = " ".join(text_of(el).split())
            break
    if not name:
        t = doc.find(".//title")
        name = " ".join((t.text or "").split()) if t is not None else ""
    roots = select(doc, cfg["root"], True)
    root_found = bool(roots)
    root = deepcopy(roots[0] if roots else (doc.find(".//body") if doc.find(".//body") is not None else doc))
    for el in select(root, FURNITURE):
        el.drop_tree() if el.getparent() is not None else None
    heads = []
    for el in select(root, HEADINGS):
        heads.append(" ".join(text_of(el).split()))
    for el in root.iter("strong", "b"):  # a bold run that is a whole line works as a heading
        parent = el.getparent()
        if parent is not None and " ".join(text_of(parent).split()) == " ".join(text_of(el).split()):
            heads.append(" ".join(text_of(el).split()))
    return name, text_of(root), "\n".join(h for h in heads if h), root_found


# --- lexicon -----------------------------------------------------------------------------------------------------------
def load_lexicon() -> list[dict]:
    rows = list(csv.DictReader(open(HERE / "awards_lexicon.csv", newline="")))
    for r in rows:
        r["re"] = re.compile(r["pattern"], 0 if r["case"] == "s" else re.I)
        r["specific"] = r["specific"] == "1"
    return rows


def match_awards(text: str, lexicon: list[dict]) -> list[dict]:
    """Every lexicon match, in lexicon order, masking spans already taken (most specific entries come first)."""
    taken = list(text)
    hits = []
    for entry in lexicon:
        for m in entry["re"].finditer("".join(taken)):
            s, e = m.span()
            if e <= s:
                continue
            hits.append({"id": entry["id"], "family": entry["family"], "specific": entry["specific"],
                         "text": " ".join(m.group(0).split()), "start": s, "end": e})
            taken[s:e] = "\u0000" * (e - s)
    return hits


def quote(text: str, s: int, e: int, pad: int = 70) -> str:
    q = text[max(0, s - pad):min(len(text), e + pad)]
    return " ".join(q.split())


# --- urls ------------------------------------------------------------------------------------------------------------
def norm_url(u: str) -> str:
    s = urlsplit(u)
    q = [(k, v) for k, v in parse_qsl(s.query, keep_blank_values=True) if k != "returnto"]
    path = re.sub(r"/index\.html?$", "", s.path).rstrip("/") or "/"
    return urlunsplit(("https", s.netloc.lower(), path, urlencode(sorted(q)), ""))


# --- discovery -------------------------------------------------------------------------------------------------------
def discovery_labels(crawl_dir: Path) -> tuple[str, dict[str, str], dict[str, list[str]]]:
    """Latest discovery run: {stem: '+'.join(labels)} and {stem: AWARD entities} (xtra-discovery format only)."""
    runs = sorted((crawl_dir / "discovery").glob("*/labels.json"))
    if not runs:
        return "", {}, {}
    f = runs[-1]
    d = json.load(open(f))
    labels: dict[str, set] = defaultdict(set)
    awards: dict[str, list[str]] = {}
    if isinstance(d, list):  # Studio-rule format: {label, rule_id, stem}
        for x in d:
            labels[x["stem"]].add(f"{x['label']}({x['rule_id']})")
    else:
        for p in d.get("pages", []):
            labels[p["stem"]].update(p.get("labels") or [])
            ents = p.get("entities") or {}
            if isinstance(ents, dict) and ents.get("AWARD"):
                awards[p["stem"]] = ents["AWARD"]
    return f.parent.name, {k: "+".join(sorted(v)) for k, v in labels.items()}, awards


# --- sweep -----------------------------------------------------------------------------------------------------------
def kind_of(cat: str, cfg: dict, url: str, doc, name: str) -> str:
    root = select_one(doc, cfg["root"], True)
    if cfg.get("login") and re.search(cfg["login"], url):
        return "login"
    if cfg["program"] and label_reason(cfg["program"], url, root) == "matched":
        return "program"
    if label_reason(cfg["course"], url, root) == "matched":
        return "course"
    if re.search(cfg["index"], url):
        return "index"
    if PEOPLE_NAME.search(name):
        return "people"
    if INDEX_NAME.search(name) and not re.search(r"^(?:college|school|department|division) of", name, re.I):
        return "index"
    if re.search(cfg["dept"], url):
        return "department"
    return "other"


# Not named awards: a person with their degree ("John Drale, Ph.D."), documents, and headings whose "field" is a
# rule word ("Summary of AA/AS", "Time Limitation for Master's", "Direct-Track BS-PhD").
PERSON = re.compile(r"^(?:Dr\.\s)?[A-Z][a-z]+(?:\s[A-Z]\.)?(?:\s[A-Z][a-z'-]+)+,\s*(?:" + _ABBR + r")")
NOT_AN_AWARD = re.compile(r"\b(?:birth|marriage|death|eligibility|I-20|benefit|recognition, or|covers?)\b", re.I)
GENERIC_FIELD = re.compile(
    r"^(?:Summary|Requirements?|Petitioning|Completed|Successful|Applicants|Time|Admission|Foundations|Senior|Early"
    r"|Direct|Academic|Technical|List|Graduation|General|Degree|Progress|Director|Teacher|Instrument|Copy|Components)\b")


def named_awards(text: str) -> list[str]:
    if PERSON.search(text):
        return []
    out = []
    for m in NAMED_AWARD.finditer(text):
        t = " ".join(m.group(0).split())
        if not NOT_AN_AWARD.search(t) and not GENERIC_FIELD.search(t):
            out.append(t)
    return out


def award_statements(text: str) -> list[str]:
    """S4 quotes, minus documents, high-school diplomas and the conduct-code boilerplate."""
    out = []
    for m in AWARD_STATEMENT.finditer(text):
        q = quote(text, m.start(), m.end(), 40)
        if not re.search(r"high school|benefit|eligibility|covers|transcript|submitted|I-20", q, re.I):
            out.append((m.start(), q))
    return out


def signals(kind: str, name: str, text: str, heads: str, lexicon) -> list[str]:
    if kind in ("login", "index", "people"):
        return []
    out = []
    if kind == "program":
        out.append("S1")
    if any(h["specific"] and h["family"] != "program-part" for h in match_awards(name, lexicon)) \
            and not LISTING_NAME.search(name):
        out.append("S2")
    if kind in ("department", "other", "course") and any(named_awards(line) for line in heads.split("\n")):
        out.append("S3")
    stmts = award_statements(text)
    if kind in ("course", "department") and stmts:
        out.append("S4")
    elif kind == "other" and any(COMPLETION.search(q) for _, q in stmts):
        out.append("S4")
    if kind == "course" and SELF_CERT.search(text):
        out.append("S5")
    return out


def main() -> int:
    lexicon = load_lexicon()
    pages_rows, hit_rows = [], []
    summary: dict = {"catalogs": {}}
    for cat, cfg in CATALOGS.items():
        crawl_dir = DATA / cfg["folder"] / cfg["crawl"]
        disc_run, disc, disc_awards = discovery_labels(crawl_dir)
        groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
        metas = sorted((crawl_dir / "pages").glob("*.meta.json"))
        for m in metas:
            meta = json.load(open(m))
            if not (crawl_dir / "pages" / f"{meta['stem']}.html").exists():
                continue
            groups[norm_url(meta["final_url"])].append((meta["stem"], meta["final_url"]))
        kinds = Counter()
        for nurl, members in sorted(groups.items()):
            members.sort()
            stem, url = members[0]
            html = (crawl_dir / "pages" / f"{stem}.html").read_bytes()
            doc = parse(html)
            name, text, heads, root_found = page_content(doc, cfg)
            kind = kind_of(cat, cfg, url, doc, name)
            own = f"{name}\n{text}"
            hits = match_awards(own, lexicon)
            sig = signals(kind, name, text, heads, lexicon)
            fam = Counter(h["family"] for h in hits)
            forms = Counter(h["text"] for h in hits if h["specific"] or h["family"] == "program-part")
            kinds[kind] += 1
            row = {
                "catalog": cat, "url": nurl, "stem": stem, "copies": len(members), "kind": kind,
                "name": name[:200], "root_found": int(root_found), "text_chars": len(text),
                "candidate": int(bool(sig)), "candidate_reasons": "+".join(sig),
                "n_award_hits": len(hits), "n_specific_hits": sum(h["specific"] for h in hits),
                **{f"n_{f}": fam.get(f, 0) for f in ("degree", "certificate", "microcredential", "badge",
                                                       "certification", "license", "diploma", "apprenticeship",
                                                       "program-part", "other")},
                "award_forms": "; ".join(f"{k} x{v}" for k, v in forms.most_common()),
                "named_awards_in_headings": "; ".join(dict.fromkeys(a for line in heads.split("\n") for a in named_awards(line)))[:600],
                "award_statement": " | ".join(q for _, q in award_statements(text))[:600],
                "prepares_for": " | ".join(quote(text, m.start(), m.end(), 30) for m in PREPARES_FOR.finditer(text))[:600],
                "xtra_discovery_run": disc_run, "xtra_labels": disc.get(stem, ""),
                "xtra_awards": "; ".join(disc_awards.get(stem, [])),
            }
            pages_rows.append(row)
            for h in hits:
                hit_rows.append({"catalog": cat, "url": nurl, "kind": kind, "candidate": row["candidate"],
                                 "lexicon_id": h["id"], "family": h["family"], "specific": int(h["specific"]),
                                 "in_name": int(h["end"] <= len(name)), "text": h["text"],
                                 "quote": quote(own, h["start"], h["end"])})
        summary["catalogs"][cat] = {"crawl": cfg["crawl"], "saved_pages": len(metas), "distinct_pages": len(groups),
                                    "kinds": dict(kinds), "discovery_run": disc_run}
        print(cat, len(metas), "->", len(groups), dict(kinds), file=sys.stderr)

    cols = list(pages_rows[0])
    with open(OUT / "pages.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(pages_rows)
    import pyarrow as pa
    import pyarrow.parquet as pq

    pq.write_table(pa.Table.from_pylist(hit_rows), OUT / "award_hits.parquet", compression="zstd")
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
