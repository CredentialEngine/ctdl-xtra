"""Competency Framework inventory: a scripted sweep of every distinct page of the five #571 catalogs (read-only).

Run from the repo's golden-dataset-studio folder:

    uv run python docs/qrspi/competencies/research/scripts/sweep_competencies.py

Reads   ~/review-ui-v3-data/xtra-cli-output/<catalog>/<crawl>/pages/<stem>.html (the local mirror)
        docs/qrspi/credentials/research/pages.csv          page kind and Credential-candidate flag per distinct page
        docs/qrspi/credentials/research/credentials-draft.csv   pages that name a credential (for the linking check)
Writes  research/pages.csv               one row per distinct page
        research/frameworks-draft.csv    one row per framework found (included and excluded)
        research/competencies-draft.csv  one row per competency of an included framework
        research/summary.json            the counts quoted in inventory.md
Nothing is written anywhere else. Reruns are byte-identical (sorted input, no clocks, no randomness).

How a page is read
------------------
The page's own content only: the catalog's content root (the Credential sweep's `CATALOGS[cat]["root"]`) with
nav/header/footer/aside/breadcrumbs removed (Credential's `FURNITURE`) and, in addition, tab strips
(`[role=tablist]`, `#tabs`, `ul.tabs`): WVU and Marshall print a "Learning Outcomes" tab label on pages whose tab is
empty, and AVC prints an "Institutional Learning Outcomes" menu link on every page (that link lives outside
`#mainContent`, so the content root already drops it).

The root is flattened into *lines*: one per block element (p, li, h1-h6, td, ...) or per <br>-separated run, each
remembering its element: tag, how many <li> it sits in, its top-level <li>, its table row, whether it is a heading
(h1-h6, dt, or a bold run that is the whole line), the tab/accordion it sits in, and the course block it sits in
(Marshall/WVU `div.courseblock`, CCSF `.course-summary-wrapper`).

What a framework is (the settled rule)
--------------------------------------
A lead-in followed by its list. Lead-ins:
  heading lead-in   a heading line naming outcomes/objectives/competencies ("Program Outcomes", "Major Learning
                    Outcomes", "Learning Outcomes:", "Student Learning Outcomes", "Course Objectives"); also a bold
                    "Learning Outcomes:" run that ends a paragraph line (CCSF prints it glued to the previous text)
  sentence lead-in  a line ending in ":" that says what learners/graduates will be able to do ("Following the
                    completion of this program, graduates will be able to:")
After a heading lead-in, an optional sub-heading (WVU "Physical Education Teacher Education", AVC "Administration of
Justice AA") and an optional intro sentence (a sentence lead-in) are read, then the items:
  li                top-level <li> of the first list; deeper <li> are sub-points, kept inside their parent's text
  table             one item per table row (AVC prints each outcome as a row)
  numbered lines    consecutive non-heading lines that start "1." / "1)"
  lines             consecutive non-heading lines (one item each)
  sentences         a single paragraph after the lead-in holding two or more sentences: one item per sentence
Items stop at the next heading, the next lead-in, the end of the list/table, or (lines) the first line that is not a
statement. A sub-heading followed by another list under the same heading lead-in starts a second framework.
  prose             a sentence with "students will be able to <verb>..." inside a description and no list: recorded
                    as a framework of one competency, list form "prose", tier `maybe` (it is not a lead-in + list)

Excluded (counted, not drafted as competencies): ABET "Program Educational Objectives", missions, "objectives are
to:", technical standards, institutional / general-education / baccalaureate outcomes, "competencies" lists that are
course names, pointers ("Please refer to the program's webpage"), and anything on a department/index/other page.

Identifiers (proposal under review)
-----------------------------------
normalize(s) = s.lower() with every whitespace character and every dash (-, en dash, em dash, minus) removed;
everything else (letters, digits, punctuation) kept.
  framework id   "competencyframework-" + normalize(course code) when the parent is a course with a printed code,
                 else "competencyframework-" + normalize(parent name)
  competency id  "competency-" + sha256(framework id + "\n" + normalize(text)).hexdigest()[:12]
where text is the competency text with leading numbering ("1.", "a)", "(2)") removed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CRED = OUT.parent.parent / "credentials" / "research"
sys.path.insert(0, str(CRED / "scripts"))
import sweep as csweep  # noqa: E402  (Credential sweep: CATALOGS, FURNITURE, norm_url, text_of)

from golden_datasets.engine import parse, select, select_one  # noqa: E402

CATS = ["avc", "ccsf", "marshall", "ualr", "wvu"]
TABSTRIP = "[role=tablist], #tabs, ul.tabs, .tab_nav, nav"
BLOCK = csweep.BLOCK | {"th", "td"}
HEAD_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "dt", "caption", "legend"}
COURSEBLOCK = "div.courseblock, .course-summary-wrapper"
COURSE_TITLE = "p.courseblocktitle, .detail-code, .course-title-units-row"
_WS = re.compile(r"\s+")
TAB_CLASSES = {"tab_content", "tab-pane", "tabpanel"}
ACC_CLASSES = {"accordionheader", "accordion", "accordion-item", "accordion-collapse", "panel-collapse", "collapse"}

# --- vocabulary ---------------------------------------------------------------------------------------------------
# A heading lead-in: a short heading that names a list of outcomes / objectives / competencies.
HEAD_LEADIN = re.compile(
    r"^(?:the\s+)?(?:[A-Z][\w.&/'’-]*\s+){0,4}?"
    r"(?:learning\s+outcomes?|student\s+outcomes?|program\s+outcomes?|course\s+outcomes?|practice\s+outcomes?"
    r"|outcomes?|(?:learning\s+|course\s+|program\s+|educational\s+|instructional\s+)?objectives?"
    r"|(?:core\s+|program\s+|major\s+|profession-wide\s+|program\s+specific\s+)?competencies"
    r"|goals\s+and\s+objectives|objectives\s+and\s+outcomes|(?:learning|program|educational)\s+goals)"
    r"(?:\s+(?:for|of)\s+[^:]{1,80})?\s*:?\s*$", re.I)
# Heading words that are a course / program / emphasis name, not a list heading ("Health Outcomes Research
# Designs", "Cultural Competencies in Sport ...", "Certificate of Competency").
HEAD_NOT = re.compile(r"\b(?:research|designs?|seminar|practice in|pharmacy|patient reported|health outcomes|"
                      r"cultural compet|certificate of competency|in sport|in clinical|emphasis|practicum|"
                      r"\d\s*(?:credit )?hours?|\(\w+\)$)", re.I)
# A sentence lead-in: says what learners will be able to do and ends with a colon.
SENT_LEADIN = re.compile(
    r"\b(?:able|prepared|expected|equipped)\s+to\b[^:]*:\s*$"
    r"|\b(?:students?|graduates?|learners?|candidates?|majors?|graduate|participants?|you)\b[^:]*"
    r"\b(?:will|should|shall|would)\b(?:\s+[\w-]+){0,3}\s*:\s*$"
    r"|\b(?:outcomes?|objectives?|competenc(?:y|ies)|skill\s+sets?)\b[^:]*:\s*$", re.I)
ADMIN = re.compile(r"\b(?:register|submit(?:ted)?|enroll|required\s+to|notified|criteria|application|admission|admitted"
                   r"|acceptance|tuition|refund|deadline|choose|select|elect|credit\s+hours|semester\s+hours|following\s+courses"
                   r"|requirements?|recommended\s+for|examples\s+of|view\s+the|adhere|final\s+exam|entering"
                   r"|must\s+complete|apply|grade|gpa|petition)\b", re.I)
VERBS = set("""analyze apply articulate assess communicate compare construct create critique define demonstrate describe
design develop differentiate discuss distinguish evaluate examine explain express formulate identify illustrate
integrate interpret investigate list manage operate organize perform plan practice prepare produce recognize
recall relate research select solve summarize synthesize use utilize write understand know appreciate employ
exhibit display conduct collaborate engage implement model participate produce propose reflect respond show
think value work read speak listen locate determine estimate calculate compose classify contrast defend
demonstrates applies analyzes uses develops identifies understands communicates evaluate translate adapt
advocate build combine compute contribute coordinate create debate deliver diagnose document edit establish
facilitate generate incorporate influence inform lead maintain measure monitor navigate negotiate obtain
outline present promote provide recommend reconcile record report represent review schedule critically
effectively independently competently professionally possess acquire achieve attain gain have be cultivate
foster recognize appraise assemble categorize cite conclude convey decide derive detect discriminate draft
explore forecast frame justify label match name observe order paraphrase predict prioritize prove question
rank rate rewrite sequence sketch specify state structure test trace transfer verify""".split())
# ABET-style noun-phrase outcomes: "An ability to ...", "Knowledge of ...", "Proficiency in ..."
NOUN_OUTCOME = re.compile(r"(?:an?\s+|the\s+)?(?:advanced\s+|broad\s+|strong\s+|basic\s+|working\s+)?(?:abilit(?:y|ies)|knowledge"
                          r"|understanding|proficiency|competen(?:ce|cy|cies)|skills?|awareness|appreciation|recognition"
                          r"|capacity|familiarity|mastery|expertise|commitment|fluency|literacy)\b", re.I)
PROSE = re.compile(r"\b(?:students?|learners?|graduates?|participants?)\s+(?:will|should)\s+be\s+able\s+to\s+"
                   r"(?!(?:take|enroll|register|use the|choose|select|view|apply for|transfer|complete)\b)", re.I)
# Outcome words anywhere in the page's own text: the `maybe` tier.
MAYBE = re.compile(r"\blearning\s+outcomes?\b|\bstudent\s+outcomes?\b|\bprogram\s+outcomes?\b|\bcourse\s+outcomes?\b"
                   r"|\b(?:course|learning|program|instructional)\s+objectives?\b|\bcompetenc(?:y|ies)\b"
                   r"|\b(?:will|should)\s+be\s+able\s+to\b|\bgraduates\s+will\b|\bstudents\s+will\s+(?:demonstrate|be able)",
                   re.I)
NUMBERED = re.compile(r"^\s*(?:\(?\d{1,2}[.)](?!\d)\s*|\(?[a-hA-H][.)]\s+|[ivxIVX]{1,4}[.)]\s+|[•·▪◦*]\s*|[\-–]\s+)(?=\S)")

EXCLUDE = [  # (reason, regex over heading + intro); first that matches
    ("abet-program-educational-objectives", re.compile(r"program\s+educational\s+objectives|^educational\s+objectives"
                                                       r"|after\s+graduation,?\s+students\s+will\s+accomplish"
                                                       r"|graduates\s+will\s+continue\s+to", re.I)),
    ("objectives-are-to", re.compile(r"objectives?\b[^:]{0,80}?\b(?:are|is)\s+to\b", re.I)),
    ("mission", re.compile(r"^(?:(?:the|our)\s+)?(?:[\w’'&]+\s+){0,4}?mission\b", re.I)),
    ("technical-standards-or-admission", re.compile(r"technical\s+standards|essential\s+functions|for\s+entering"
                                                    r"|\bapplicants?\b|admission", re.I)),
    ("institutional-or-gen-ed", re.compile(r"institutional\s+learning|baccalaureate\s+learning|general\s+education"
                                           r"|gen(?:eral)?\.?\s*ed\b|core\s+curriculum|coursework,\s+a\s+student", re.I)),
    ("pointer-no-list", re.compile(r"please\s+refer|refer\s+to\s+the\s+program", re.I)),
]
NOT_STATEMENT = re.compile(r"^(?:total|required|electives?|choose|select|semester|year|fall|spring|summer|credit|units?)\b"
                           r"|\b(?:credit\s+hours|units)\s*$|^[A-Z]{2,5}\s?\d{2,4}", re.I)


def norm_ws(s: str) -> str:
    return _WS.sub(" ", s).strip()


def normalize(s: str) -> str:
    return re.sub(r"[\s\-‐-―−]+", "", s.lower())


def strip_numbering(s: str) -> str:
    return NUMBERED.sub("", s, count=1).strip()


def short_hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


# --- lines -------------------------------------------------------------------------------------------------------
_LAYOUT: dict = {}


def layout_table(t) -> bool:
    """A table used for page layout (UALR's Acalog pages put the whole page in one), not a table of data: it holds
    paragraphs, lists, nested tables or top-level headings."""
    if t not in _LAYOUT:  # keyed by the element itself (kept alive by the dict); cleared per page in lines_of
        _LAYOUT[t] = any(True for _ in t.iter("p", "ul", "ol", "h1", "h2")) or len(t.findall(".//table")) > 0
    return _LAYOUT[t]


class Line:
    __slots__ = ("text", "el", "tag", "li_depth", "top_li", "list_el", "row", "table", "heading", "head_level",
                 "container", "cont_el", "hidden", "cblock", "bold_tail", "i")

    def __init__(self, text, el, root):
        self.text, self.el = text, el
        self.tag = el.tag
        lis, cont, hidden, cblock, cont_el = [], "", False, None, None
        row = table = lst = row_seen = None
        a = el
        while a is not None and a is not root.getparent():
            if a.tag == "li":
                lis.append(a)
            if a.tag in ("ul", "ol") and lst is None:
                lst = a
            if a.tag == "table" and table is None and not layout_table(a):
                table = a
                row = row_seen
            if a.tag == "tr" and row_seen is None:
                row_seen = a
            toks = set((a.get("class") or "").split())
            if not cont:
                if toks & TAB_CLASSES or a.get("role") == "tabpanel":
                    cont, cont_el = "tab", a
                elif toks & ACC_CLASSES or a.tag == "details":
                    cont, cont_el = "accordion", a
            if a.get("aria-hidden") == "true":
                hidden = True
            if cblock is None and a.tag == "div" and re.search(r"\b(?:courseblock|course-summary-wrapper)\b", a.get("class") or ""):
                cblock = a
            a = a.getparent()
        self.li_depth = len(lis)
        self.top_li = lis[-1] if lis else None
        self.list_el = lst
        self.row, self.table = row, table
        self.container, self.cont_el, self.hidden, self.cblock = cont, cont_el, hidden, cblock
        self.heading = el.tag in HEAD_TAGS and row is None
        self.head_level = int(el.tag[1]) if re.fullmatch(r"h[1-6]", el.tag or "") else (7 if self.heading else 9)
        self.bold_tail = ""
        # a bold run that is the whole line works as a heading (level 7); a bold run ending the line is kept
        if not self.heading and row is None:
            nt = norm_ws(text)
            for b in el.iter("strong", "b"):
                bt = norm_ws("".join(b.itertext()))
                if not bt:
                    continue
                if nt == bt:
                    self.heading, self.head_level = True, 7
                    break
                if nt.endswith(bt) and len(bt) < 60:
                    self.bold_tail = bt


def lines_of(root) -> list[Line]:
    """Flatten the root into lines, each tied to the innermost block element that holds its text."""
    _LAYOUT.clear()
    out: list[Line] = []
    buf: list[str] = []
    owner = [root]

    def flush():
        t = norm_ws("".join(buf))
        buf.clear()
        if t:
            out.append(Line(t, owner[-1], root))

    def walk(node):
        tag = node.tag if isinstance(node.tag, str) else None
        if tag is None:
            if node.tail:
                buf.append(node.tail)
            return
        if tag in ("script", "style", "noscript", "template"):
            if node.tail:
                buf.append(node.tail)
            return
        if tag == "br":
            flush()
            if node.tail:
                buf.append(node.tail)
            return
        is_block = tag in BLOCK
        if is_block:
            flush()
            owner.append(node)
        if node.text:
            buf.append(node.text)
        for c in node:
            walk(c)
        if is_block:
            flush()
            owner.pop()
        if node.tail:
            buf.append(node.tail)

    walk(root)
    for i, ln in enumerate(out):
        ln.i = i
    return out


# --- frameworks ----------------------------------------------------------------------------------------------------
def heading_leadin(ln: Line) -> str:
    """The lead-in heading text if this line is one, else ''."""
    t = ln.text
    if ln.heading and len(t) <= 90 and HEAD_LEADIN.match(t) and not HEAD_NOT.search(t):
        return t
    if ln.bold_tail and HEAD_LEADIN.match(ln.bold_tail) and ln.bold_tail.endswith(":") and not HEAD_NOT.search(ln.bold_tail):
        return ln.bold_tail
    if not ln.heading and ln.li_depth == 0 and ln.row is None and len(t) <= 45 and t.endswith(":") \
            and HEAD_LEADIN.match(t) and not HEAD_NOT.search(t):
        return t
    return ""


def same_box(a: Line, b: Line) -> bool:
    """Both lines sit in the same tab panel / accordion panel."""
    if a.cont_el is None or b.cont_el is None:
        return False
    x = b.el
    while x is not None:
        if x is a.cont_el:
            return True
        x = x.getparent()
    return False


def leadin_text(ln: Line) -> str:
    return split_sentences(ln.text)[-1] if len(ln.text) > 300 else ln.text


def sentence_leadin(ln: Line) -> bool:
    """The line's last sentence says what learners will be able to do and ends with ':' (a paragraph may end with
    its lead-in: "... The minor provides ... Students who complete the minor should be able to:")."""
    if ln.li_depth or ln.row is not None or not ln.text.rstrip().endswith(":"):
        return False
    last = split_sentences(ln.text)[-1] if len(ln.text) > 300 else ln.text
    return len(last) <= 300 and bool(SENT_LEADIN.search(last)) and not ADMIN.search(last)


def split_sentences(t: str) -> list[str]:
    parts = re.split(r"(?<=[a-z0-9)\]][.!?])\s*(?=[A-Z])", t)
    return [p.strip() for p in parts if p.strip()]


# A sub-heading or intro that names a parent record (a degree, certificate, track, emphasis, course): it starts a
# framework of its own. Any other sub-heading ("Knowledge", "Goal 1: ...", "Medical Knowledge") is a category inside
# the current framework.
PARENTISH = re.compile(
    r"\b(?:B\.?A|B\.?S\w*|M\.?S\w*|M\.?A|Ph\.?\s?D|Ed\.?D|D\.?N\.?P|MSN|BSN|MBA|MPH|MHA|M\.?F\.?A|B\.?F\.?A|AA|AS|AAS"
    r"|A\.A|A\.S|AA-T|AS-T|Bachelor|Master'?s?|Doctor(?:ate)?|Associate|Certificate|Cert|Minor|Major|Degree|Track"
    r"|Emphasis|Concentration|Option|Specialization|AoE|Level\s+\d|Ph\.D\.)\b|^[A-Z]{2,5}\s?\d{2,4}", re.I)
# A sub-heading that ends the outcomes section (the page moves on to requirements).
STOP_SUB = re.compile(r"requirement|admission|eligib|application|completion\s+time|course\s+(?:list|sequence|information)"
                      r"|recommended|plan\s+of\s+study|semester|electives|prerequisite|tuition|fees|polic(?:y|ies)"
                      r"|degree\s+designation|graduation|curriculum|course\s+work|coursework|student\s+opportunit", re.I)


def is_sub(ln: Line) -> bool:
    """A sub-heading inside a section: a heading line, or a short label paragraph ending with ':'."""
    if ln.li_depth or ln.row is not None:
        return False
    if ln.heading and len(ln.text) <= 150:
        return True
    return len(ln.text) <= 80 and ln.text.endswith(":") and not NUMBERED.match(ln.text) and not sentence_leadin(ln)


def nested_leadin(ln: Line) -> str:
    """A plain paragraph that is itself a lead-in heading ("Program Outcomes", "Student Learning Outcomes")."""
    if ln.li_depth or ln.row is not None or ln.heading:
        return ""
    t = ln.text
    if len(t) <= 60 and HEAD_LEADIN.match(t) and not HEAD_NOT.search(t) and not re.search(r"[.;]$", t):
        return t
    return ""


def li_items(seg: list[Line]):
    """Top-level <li> items of a run (sub-points kept in the parent's text). Numbered paragraphs with <li> under them
    make the paragraphs the items and the <li> their sub-points."""
    has_sub = False
    numbered_p = [x for x in seg if x.li_depth == 0 and x.row is None and NUMBERED.match(x.text)]
    if numbered_p:
        items, cur = [], None
        for x in seg:
            if x.li_depth == 0 and NUMBERED.match(x.text):
                cur = [x]
                items.append(cur)
            elif x.li_depth > 0 and cur is not None:
                cur.append(x)
                has_sub = True
        return [(" ".join(y.text for y in it), it) for it in items], "numbered lines", has_sub
    lis = [x for x in seg if x.li_depth > 0]
    depth = min(x.li_depth for x in lis)
    groups: dict = {}
    order = []
    for x in lis:
        a, chain = x.el, []
        while a is not None:
            if a.tag == "li":
                chain.append(a)
            a = a.getparent()
        chain.reverse()
        anchor = chain[depth - 1]
        if anchor not in groups:
            groups[anchor] = []
            order.append(anchor)
        if x.li_depth > depth:
            has_sub = True
        groups[anchor].append(x)
    return [(" ".join(y.text for y in groups[a]), groups[a]) for a in order], "li", has_sub


def row_items(seg: list[Line]):
    rows: dict = {}
    order = []
    for x in seg:
        if x.row is None:
            continue
        if x.row not in rows:
            rows[x.row] = []
            order.append(x.row)
        rows[x.row].append(x)
    items = [(" ".join(y.text for y in rows[r]), rows[r]) for r in order]
    numbered = sum(bool(NUMBERED.match(t)) for t, _ in items) >= max(1, len(items) // 2)
    return items, "table" + (" (numbered)" if numbered else ""), False


def seg_items(seg: list[Line]):
    """(items, form, has_sub) for the lines of one segment (no sub-headings or intros inside)."""
    if not seg:
        return [], "", False
    if any(x.li_depth > 0 for x in seg):
        return li_items(seg)
    if any(x.row is not None for x in seg):
        return row_items(seg)
    paras = [x for x in seg if not x.heading]
    items, form = lines_framework(paras)
    return items, form, False


def is_statement(t: str) -> bool:
    t = strip_numbering(t)
    t = re.sub(r"^(?:(?:objective|outcome|plo|slo|goal|peo|so)[\s#-]*\d+\s*[:.\-–—]*|[A-Z][\w &/,'’-]{1,60}?\s*(?::|\s[-–—]+)\s*)", "",
               t, flags=re.I).strip()
    w = re.match(r"[A-Za-z]+", t)
    first = [x.lower().rstrip("s") for x in re.findall(r"[A-Za-z]+", t)[:6]]
    return bool(w and w.group(0).lower() in VERBS) or any(x in VERBS for x in first[1:]) or bool(re.search(r"\b(?:will|able to|should|can|ability to)\b", t, re.I)) \
        or bool(NOUN_OUTCOME.match(t))


def lines_framework(group: list[Line]) -> tuple[list, str]:
    items = []
    for x in group:
        if NOT_STATEMENT.search(x.text) or len(x.text) < 12:
            if items:
                break
            continue
        items.append((x.text, [x]))
    if not items:
        return [], ""
    numbered = sum(bool(NUMBERED.match(t)) for t, _ in items)
    if len(items) == 1 and len(split_sentences(items[0][0])) >= 2:
        return [(x, items[0][1]) for x in split_sentences(items[0][0])], "sentences"
    if numbered >= 2 and numbered >= len(items) / 2:
        return items, "numbered lines"
    return items, "lines"


def scope_end(lines: list[Line], i: int) -> int:
    """End (exclusive) of a lead-in's section: the next heading of the same or higher rank (any heading for a sentence
    lead-in), the next heading lead-in, a sub-heading that moves on to requirements, or the end of the tab/accordion
    panel or course block the lead-in sits in."""
    lead = lines[i]
    lvl = lead.head_level if lead.heading else 9
    # the lead-in is the title of its own accordion panel (AVC "Program Outcomes"): the panel is its section
    panel_title = lead.container == "accordion"
    j = i - 1
    while panel_title and j >= 0 and same_box(lead, lines[j]):
        if len(lines[j].text) >= 15:  # only a "Toggle" button label may come before the panel's title
            panel_title = False
        j -= 1
    k = i + 1
    while k < len(lines):
        ln = lines[k]
        if heading_leadin(ln):
            break
        if lead.cont_el is not None and not same_box(lead, ln):
            break
        if lead.cblock is not None and ln.cblock is not lead.cblock:
            break
        if ln.heading and ln.row is None and ln.li_depth == 0:
            if STOP_SUB.search(ln.text) and any(lines[m].li_depth or lines[m].row is not None for m in range(i + 1, k)):
                break
            if ln.head_level <= lvl and not (panel_title and same_box(lead, ln)):
                break
        k += 1
    return k


def find_frameworks(lines: list[Line]) -> list[dict]:
    """Every lead-in and its list(s). See the module docstring for the rules."""
    fws = []
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        head = heading_leadin(ln)
        sent = not head and sentence_leadin(ln)
        if not head and not sent:
            i += 1
            continue
        end = scope_end(lines, i)
        # split the section into segments at sub-headings, nested lead-ins and intro sentences
        segs = []  # [kind, header_text, [lines]]
        cur = ["start", leadin_text(ln) if sent else "", []]
        k = i + 1
        while k < end:
            x = lines[k]
            if sent and x.li_depth == 0 and x.row is None and any(y.li_depth or y.row is not None for y in cur[2]):
                # a sentence lead-in's list ends at the first paragraph after the list
                break
            if is_sub(x) and STOP_SUB.search(x.text) and any(seg_items(sg[2])[0] for sg in segs + [cur]):
                break
            nl = nested_leadin(x)
            if nl:
                segs.append(cur)
                cur = ["leadin", nl, []]
            elif sentence_leadin(x):
                segs.append(cur)
                cur = ["intro", leadin_text(x), []]
            elif is_sub(x):
                segs.append(cur)
                cur = ["sub", x.text, []]
            else:
                cur[2].append(x)
            k += 1
        segs.append(cur)
        # when the section holds a list or table, paragraphs elsewhere in it are description, not competencies
        if any(y.li_depth or y.row is not None for sg in segs for y in sg[2]):
            for sg in segs:
                if not any(y.li_depth or y.row is not None or NUMBERED.match(y.text) for y in sg[2]):
                    sg[2] = []
        # build frameworks: an intro/sub with no items passes its text on to the next segment
        made = []
        pend_sub, pend_intro, pend_lead = "", (leadin_text(ln) if sent else ""), ""
        for kind, htext, seg in segs:
            if kind == "sub":
                pend_sub = htext
            elif kind == "intro":
                pend_intro = htext
            elif kind == "leadin":
                pend_lead = htext
            items, form, has_sub = seg_items(seg)
            if not items:
                continue
            names_parent = bool(PARENTISH.search(pend_sub)) or bool(PARENTISH.search(pend_intro)) or bool(pend_lead)
            if made and not names_parent and kind in ("sub", "intro", "start"):
                # a category inside the current framework
                f = made[-1]
                f["items"] += items
                f["groups"] += 1
                f["has_sub"] = f["has_sub"] or has_sub
                f["forms"].add(form)
            else:
                made.append({"lead_line": ln, "heading": head or pend_lead, "nested_leadin": pend_lead,
                             "intro": pend_intro, "subheading": pend_sub, "items": items, "form": form,
                             "forms": {form}, "has_sub": has_sub, "first_item_line": items[0][1][0], "groups": 1})
            pend_intro, pend_lead = "", ""
        for f in made:
            if f["groups"] >= 3 and all(len(ls) == 1 for _, ls in f["items"]) and f["forms"] <= {"lines", "sentences"}:
                f["form"] = "headed paragraphs"
            elif len(f["forms"]) > 1:
                f["form"] = "+".join(sorted(f["forms"]))
        fws += made
        i = max(end, i + 1) if made else i + 1
    return fws


def prose_outcomes(lines: list[Line], used: set) -> list[dict]:
    out = []
    for ln in lines:
        if ln.i in used or ln.heading:
            continue
        m = PROSE.search(ln.text)
        if not m or ln.text.rstrip().endswith(":"):
            continue
        # the sentence holding the phrase
        sents = split_sentences(ln.text)
        s = next((x for x in sents if PROSE.search(x)), ln.text)
        out.append({"lead_line": ln, "heading": "", "intro": "", "subheading": "", "items": [(s, [ln])],
                    "form": "prose", "has_sub": False, "first_item_line": ln, "sub_index": 0})
    return out


# --- parents -------------------------------------------------------------------------------------------------------
CODE = re.compile(r"^\s*([A-Z]{2,5}(?:\s|&nbsp;| )?[A-Z]?\s?\d{2,5}[A-Z]?)\b")


def course_code(name: str) -> str:
    m = CODE.match(name.replace(" ", " "))
    return norm_ws(m.group(1)) if m else ""


def block_title(cb) -> str:
    t = select_one(cb, COURSE_TITLE)
    return norm_ws("".join(t.itertext())) if t is not None else ""


def clean_course_name(t: str) -> str:
    t = re.sub(r"\s*\d+(?:-\d+)?\s+(?:Credit\s+)?Hours?\.?\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*\(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?\)\s*$", "", t)
    return t.strip(" .")


def main() -> int:
    cred_pages = {(r["catalog"], r["url"]): r for r in csv.DictReader(open(CRED / "pages.csv", newline=""))}
    cred_named = defaultdict(set)  # url -> credential names in the Credential draft
    for r in csv.DictReader(open(CRED / "credentials-draft.csv", newline="")):
        cred_named[(r["catalog"], r["url"])].add(r["name"])
    page_rows, fw_rows, comp_rows = [], [], []
    summary: dict = {"catalogs": {}}
    for cat in CATS:
        cfg = csweep.CATALOGS[cat]
        pdir = csweep.DATA / cfg["folder"] / cfg["crawl"] / "pages"
        pages = sorted((u, r) for (c, u), r in cred_pages.items() if c == cat)
        for url, cr in pages:
            stem, kind = cr["stem"], cr["kind"]
            doc = parse((pdir / f"{stem}.html").read_bytes())
            name = cr["name"]
            roots = select(doc, cfg["root"], True)
            # AVC course header: "ABDY 112:" is an h3 under the h2 name (read before the header is dropped)
            page_code = ""
            if kind == "course":
                hc = select_one(doc, "#mainContent header.header h3", True) if cat == "avc" else None
                page_code = norm_ws("".join(hc.itertext())).rstrip(": ") if hc is not None else course_code(name)
            root = deepcopy(roots[0] if roots else doc.find(".//body"))
            for el in select(root, csweep.FURNITURE + ", " + TABSTRIP):
                if el.getparent() is not None:
                    el.drop_tree()
            lines = lines_of(root)
            text = "\n".join(x.text for x in lines)
            fws = find_frameworks(lines)
            used = {x.i for f in fws for _, ls in f["items"] for x in ls} | {f["lead_line"].i for f in fws}
            fws += prose_outcomes(lines, used)
            fws.sort(key=lambda f: f["first_item_line"].i)
            # links from the page's own content to other pages that name a credential
            links = set()
            for a in root.iter("a"):
                h = a.get("href") or ""
                if not h or h.startswith(("#", "mailto:", "javascript:")):
                    continue
                from urllib.parse import urljoin
                try:
                    nu = csweep.norm_url(urljoin(url, h))
                except ValueError:
                    continue
                if nu != url and (cat, nu) in cred_named:
                    links.add(nu)
            page_fw = []
            for seq, f in enumerate(fws, 1):
                ll, fi = f["lead_line"], f["first_item_line"]
                cb = fi.cblock if fi.cblock is not None else ll.cblock
                if cb is not None:
                    pkind = "course"
                    ptitle = block_title(cb)
                    code = course_code(ptitle)
                    pname = clean_course_name(ptitle)
                elif kind == "course" and cat in ("marshall", "wvu", "ccsf"):
                    # a multi-course page (the course rule only asks for course blocks): outside a block the list
                    # belongs to the college / school / subject page itself
                    pkind, code, pname = "college", "", name
                elif kind == "course":
                    pkind, code, pname = "course", page_code, name
                else:
                    pkind, code = kind, ""
                    pname = name
                    # a sub-heading naming a degree / track becomes the parent name; a sentence that merely
                    # mentions a degree ("Upon completion of any B.F.A. ...") does not
                    if (f["subheading"] and PARENTISH.search(f["subheading"]) and len(f["subheading"]) <= 80
                            and not re.match(r"(?:upon|by|after|students|graduates|all)\b", f["subheading"], re.I)
                            and sum(1 for g in fws if g["form"] != "prose") > 1):
                        pname = f["subheading"].rstrip(": ")
                lead = f["heading"] or f["intro"]
                excl = ""
                probe = [f["heading"], f["intro"], f["subheading"]]
                if not f["heading"]:  # a sentence lead-in: the heading it sits under says what the list is for
                    above = [y for y in lines[:f["lead_line"].i] if y.heading]
                    if above:
                        probe.append(above[-1].text)
                for reason, rx in EXCLUDE:
                    if any(rx.search(x) for x in probe if x):
                        excl = reason
                        break
                if not excl and pkind in ("department", "index", "other", "people", "college"):
                    excl = f"parent-is-{pkind}-page"
                if not excl and f["form"] == "prose":
                    excl = "prose-no-list"
                share = sum(is_statement(t) for t, _ in f["items"]) / len(f["items"])
                if not excl and f["form"] in ("lines", "sentences", "numbered lines", "headed paragraphs") and share < 0.5:
                    excl = "not-outcome-statements"
                if not excl and f["form"] in ("lines", "sentences") and len(f["items"]) < 2:
                    excl = "single-line"
                fid = "competencyframework-" + normalize(code if (pkind == "course" and code) else pname)
                cred_cand = cr.get("candidate") == "1"
                row = {
                    "catalog": cat, "url": url, "stem": stem, "framework_seq_on_page": seq, "page_kind": kind,
                    "parent_kind": pkind,
                    "parent_name": pname, "course_code": code if pkind == "course" else "",
                    "lead_in_heading": f["heading"], "nested_lead_in": f.get("nested_leadin", ""), "list_header": f["subheading"], "intro_sentence": f["intro"],
                    "list_form": f["form"], "n_competencies": len(f["items"]), "n_groups": f.get("groups", 1),
                    "share_statement_like": round(share, 2), "has_sub_points": int(f["has_sub"]),
                    "container": fi.container or "none", "hidden_in_saved_html": int(fi.hidden),
                    "included": int(not excl), "excluded_reason": excl, "proposed_id": fid,
                    "page_is_credential_candidate": int(cred_cand),
                    "credentials_named_on_page": len(cred_named.get((cat, url), ())),
                    "links_to_other_credential_pages": len(links),
                    "linked_credential_page_example": sorted(links)[0] if links else "",
                    "first_competency": strip_numbering(f["items"][0][0])[:200],
                }
                page_fw.append(row)
                fw_rows.append(row)
                if not excl:
                    for pos, (t, _) in enumerate(f["items"], 1):
                        ct = strip_numbering(t)
                        comp_rows.append({"catalog": cat, "framework_id": fid, "url": url, "framework_seq_on_page": seq,
                                          "position": pos,
                                          "text": ct, "proposed_id": "competency-" + short_hash(fid + "\n" + normalize(ct))})
            listed = [r for r in page_fw if r["list_form"] != "prose"]
            if listed:
                tier = "claimed"
            elif page_fw or MAYBE.search(text):
                tier = "maybe"
            else:
                tier = "no-signal"
            inc = [r for r in page_fw if r["included"]]
            excl_reason = "" if inc or not page_fw else ";".join(sorted({r["excluded_reason"] for r in page_fw}))
            if page_fw:
                q = page_fw[0]["lead_in_heading"] or page_fw[0]["intro_sentence"] or ""
                q = (q + " " + page_fw[0]["first_competency"]).strip()
            else:
                m = MAYBE.search(text)
                q = csweep.quote(text, m.start(), m.end(), 90) if m else ""
            page_rows.append({
                "catalog": cat, "url": url, "stem": stem, "kind": kind, "name": name[:150], "tier": tier,
                "lead_ins": " | ".join(dict.fromkeys((r["lead_in_heading"] or r["intro_sentence"] or "(prose)") for r in page_fw))[:400],
                "n_frameworks": len(inc), "n_frameworks_excluded": len(page_fw) - len(inc),
                "n_competencies": sum(r["n_competencies"] for r in inc),
                "excluded_reason": excl_reason, "credential_candidate": cr.get("candidate", ""),
                "quote": q[:300],
            })
        print(cat, len(pages), file=sys.stderr)

    def write(name, rows):
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write("pages.csv", page_rows)
    write("frameworks-draft.csv", fw_rows)
    write("competencies-draft.csv", comp_rows)
    s = summary["catalogs"]
    for cat in CATS:
        pr = [r for r in page_rows if r["catalog"] == cat]
        s[cat] = {"pages": len(pr), "tiers": dict(sorted(Counter(r["tier"] for r in pr).items())),
                  "frameworks_included": sum(r["included"] for r in fw_rows if r["catalog"] == cat),
                  "competencies": sum(1 for r in comp_rows if r["catalog"] == cat)}
    json.dump(summary, open(OUT / "summary.json", "w"), indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
