"""`ceterms:LearningProgram`, the class: which pages are programs.

https://credreg.net/ctdl/terms/LearningProgram. A page is one program:
its main content is the program's one occurrence, and every property
whose class is `ceterms:LearningProgram` is read from inside it. A page
that prints two degrees is still one program.

Discovery's labels don't say which pages are programs. A program page
that names its award is labelled Credential, one that doesn't is labelled
LearningOpportunity, and some program pages carry neither. So the class
reads every page discovery profiled and tells programs apart by what the
page says about itself: its breadcrumbs, its address, a program section,
a course list, a minor, an emphasis, general education, or a sentence that
opens on the program. A page that lists or houses programs (a department, a college,
an index of programs) is not one.

A program's resource id is its external identifier (issue #368): the
program code the page prints, else `program-` and its normalized name.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from bs4 import Tag

from implementations.discover_dom import find_main
from implementations.discover_rules import (
    COURSE_CODE_RE,
    LABEL_COURSE,
    collapse,
)
from implementations.extract_run import (
    CtdlClass,
    Occurrence,
    Page,
    css_path,
)

LEARNING_PROGRAM_TERM = "ceterms:LearningProgram"

# A class, id or aria-label naming a breadcrumb trail.
BREADCRUMB_RE = re.compile(r"breadcrumb", re.IGNORECASE)
PROGRAM_WORD_RE = re.compile(r"\bprograms?\b", re.IGNORECASE)
# "program" anywhere in an address: /programs/, programs-az,
# preview_program.php?poid=…
ADDRESS_PROGRAM_RE = re.compile(r"program", re.IGNORECASE)

# A section only a program has, as a heading, a label or a tab:
# "Program Requirements", "Program Summary".
PROGRAM_SECTION_RE = re.compile(
    r"^\s*program\s+(?:requirements|summary)\b", re.IGNORECASE
)
SECTION_TAGS = (
    "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "dt", "legend",
    "button", "a",
)  # fmt: skip

# A course list: a table with at least this many rows that open on a
# course code, the courses a program requires.
COURSE_LIST_ROWS = 3

# What the program's name says it is.
MINOR_RE = re.compile(r"\bminor\b", re.IGNORECASE)
EMPHASIS_RE = re.compile(r"\b(?:area\s+of\s+)?emphas[ie]s\b", re.IGNORECASE)
GENERAL_EDUCATION_RE = re.compile(
    r"\bgeneral\s+education\b|\bgeneral\s+core\b|\bcore\s+curriculum\b",
    re.IGNORECASE,
)
# A page about general education names it in its first words, even when
# its heading is only an abbreviation: "The … General Education Transfer
# Curriculum (…) is…".
OPENS_ON_GENERAL_EDUCATION_RE = re.compile(
    r"^(?:The\s+)?(?:[\w-]+\s+){0,2}general\s+education\b", re.IGNORECASE
)

# A sentence that opens on the program: "This program…", "In this
# program…", "The program…", "The Registered Nursing program…", with at
# most four words between. Read only in the opening paragraphs, where a
# program page introduces itself; further down, a course or department
# page names the programs it belongs to.
PROGRAM_SENTENCE_RE = re.compile(
    r"(?:^|(?<=[.!?]\s))(?:In\s+)?(?:This|The)\s+(?:[\w&'’-]+\s+){0,4}?"
    r"program\b",
    re.IGNORECASE,
)
OPENING_PARAGRAPHS = 3
PROSE_WORDS = 8

# A page that houses or lists programs is named for a unit: "Department
# of Art". Not when the name goes on to a degree, as a program named for
# its department does: "Department of Petroleum Engineering, B.S.".
UNIT_HEADING_RE = re.compile(
    r"^(?:department|college|school|division)\s+of\b[^,]*$", re.IGNORECASE
)
# Or it is a list of programs, or has a section that lists them: a heading
# "Programs", "All Programs", "Programs of Study".
LIST_HEADING_RE = re.compile(
    r"^(?:all\s+)?programs(?:\s+of\s+study)?$", re.IGNORECASE
)
# A unit as a whole segment of the address path: /department/art.
UNIT_ADDRESS_RE = re.compile(
    r"/(?:departments?|colleges?|schools?|divisions?)(?:/|$)", re.IGNORECASE
)
# An index: at least this many links to program pages, which make up more
# than this share of the content's text.
INDEX_LINKS = 10
INDEX_SHARE = 0.5

# A heading that names the catalog, not the program: a banner's
# "Catalogs", "2026-27 Catalog", "Programs of Study".
CATALOG_HEADING_RE = re.compile(
    r"\bcatalogs?\b|\bprograms\s+of\s+study\b", re.IGNORECASE
)
NAME_TAGS = ("h1", "h2", "h3", "h4")

# A program code the page prints: "Major Code: 0507", "Certificate Code
# 4127", "(Code: AAAS)", "(major code BIOL)".
PROGRAM_CODE_RE = re.compile(
    r"\b(?:Major|Minor|Certificate|Program)\s+Code\s*[:\-–]?\s*"
    r"(?P<code>[A-Z]{0,3}\d{2,4})\b"
    r"|\((?:Code:|major\s+code)\s*(?P<letters>[A-Z][A-Z0-9]{3})\)"
)

# Issue #368's normalized name: lower case, only letters, digits, dots,
# hyphens and spaces kept, spaces made hyphens, at most this long.
ID_NAME_RE = re.compile(r"[^a-z0-9.\s-]")
ID_LENGTH = 100


def _root(page: Page) -> Tag:
    return find_main(page.soup) or page.soup.body or page.soup


def _text(tag: Tag) -> str:
    return collapse(tag.get_text(" ", strip=True))


def program_name(page: Page) -> str | None:
    """The program's name, as the page prints it. None without one."""
    tag = program_name_element(page)
    if tag is None:
        return None
    return _text(tag) or None


def program_name_element(page: Page) -> Tag | None:
    """The heading that prints the program's name: the one the page's
    <title> repeats.

    The content's headings and the page's h1s are the candidates, apart
    from one that names the catalog. Of those the <title> contains, the
    longest: a site prints its own h1 above the content, and a program's
    content opens with section labels as well as its name. Without one,
    the content's first heading, else the page's first h1.
    """
    soup = page.soup
    title = _text(soup.title).lower() if soup.title else ""
    headings = [h for h in _root(page).find_all(NAME_TAGS) if _may_name(h)]
    h1s = [h for h in soup.find_all("h1") if _may_name(h)]
    named = [h for h in h1s + headings if _text(h).lower() in title]
    if named:
        return max(named, key=lambda h: len(_text(h)))
    return next(iter(headings + h1s), None)


def _may_name(heading: Tag) -> bool:
    text = _text(heading)
    return bool(text) and not CATALOG_HEADING_RE.search(text)


def generated_id(name: str) -> str:
    """`program-` and the name, normalized as issue #368 says."""
    slug = ID_NAME_RE.sub("", name.lower())
    return f"program-{'-'.join(slug.split())}"[:ID_LENGTH].rstrip("-")


def program_code(page: Page) -> str | None:
    """The program code the page prints, or None."""
    match = PROGRAM_CODE_RE.search(_text(_root(page)))
    if match is None:
        return None
    return match.group("code") or match.group("letters")


def program_identifier(page: Page) -> str | None:
    """The program's external identifier: the program code the page
    prints, else its generated id. None with neither."""
    code = program_code(page)
    if code is not None:
        return code
    name = program_name(page)
    return generated_id(name) if name else None


def opening_prose(root: Tag, count: int = OPENING_PARAGRAPHS) -> list[str]:
    """The first paragraphs that read as prose: a <p>, or a <div> with no
    block inside, of at least eight words."""
    paragraphs: list[str] = []
    for tag in root.find_all(["p", "div"]):
        if tag.name == "div" and tag.find(["p", "div"]):
            continue
        text = _text(tag)
        if len(text.split()) >= PROSE_WORDS and re.search(r"[a-z]", text):
            paragraphs.append(text)
            if len(paragraphs) == count:
                break
    return paragraphs


def is_program(page: Page) -> bool:
    """Whether the page is one program: it says so, and it doesn't list
    or house programs."""
    root = _root(page)
    name = program_name(page) or ""
    section = _has_program_section(root)
    if _is_listing(page, root, name, section=section):
        return False
    return (
        section
        or _has_course_list(root)
        or _breadcrumbs_say_program(page)
        or bool(ADDRESS_PROGRAM_RE.search(page.url))
        or bool(MINOR_RE.search(name))
        or bool(EMPHASIS_RE.search(name))
        or bool(GENERAL_EDUCATION_RE.search(name))
        or _opens_on_the_program(page, root)
    )


def _has_program_section(root: Tag) -> bool:
    return any(
        PROGRAM_SECTION_RE.match(_text(tag))
        for tag in root.find_all(SECTION_TAGS)
    )


def _has_course_list(root: Tag) -> bool:
    for table in root.find_all("table"):
        rows = [
            row
            for row in table.find_all("tr")
            if COURSE_CODE_RE.match(_text(row))
        ]
        if len(rows) >= COURSE_LIST_ROWS:
            return True
    return False


def _breadcrumbs_say_program(page: Page) -> bool:
    for tag in page.soup.find_all(True):
        words = " ".join(
            [
                " ".join(tag.get("class") or []),
                tag.get("id") or "",
                tag.get("aria-label") or "",
            ]
        )
        if BREADCRUMB_RE.search(words) and PROGRAM_WORD_RE.search(_text(tag)):
            return True
    return False


def _opens_on_the_program(page: Page, root: Tag) -> bool:
    """The opening paragraphs open on the program: the first names general
    education as its first words, or a sentence opens on the program. A
    course page's opening is its description, which names the program
    the course belongs to, so that sentence doesn't count there."""
    paragraphs = opening_prose(root)
    if paragraphs and OPENS_ON_GENERAL_EDUCATION_RE.search(paragraphs[0]):
        return True
    if LABEL_COURSE in (page.profile.get("labels") or []):
        return False
    return any(PROGRAM_SENTENCE_RE.search(p) for p in paragraphs)


def _is_listing(page: Page, root: Tag, name: str, *, section: bool) -> bool:
    """A unit's page or a list of programs: named for a department,
    college, school or division; headed or sectioned "Programs"; under a
    unit's address; or mostly links to program pages."""
    first = root.find(NAME_TAGS)
    if any(
        UNIT_HEADING_RE.search(h) for h in (name, _text(first) if first else "")
    ):
        return True
    if any(LIST_HEADING_RE.match(_text(h)) for h in root.find_all(NAME_TAGS)):
        return True
    if UNIT_ADDRESS_RE.search(urlsplit(page.url).path):
        return True
    return not section and _is_index(root)


def _is_index(root: Tag) -> bool:
    links = [
        a
        for a in root.find_all("a", href=True)
        if ADDRESS_PROGRAM_RE.search(a["href"])
    ]
    if len(links) < INDEX_LINKS:
        return False
    linked = sum(len(_text(a)) for a in links)
    return linked > INDEX_SHARE * max(len(_text(root)), 1)


def program_occurrences(page: Page) -> list[Occurrence]:
    """The page's main content as one program, or nothing on a page that
    isn't a program."""
    if not is_program(page):
        return []
    root = _root(page)
    return [
        Occurrence(
            element=root,
            css_path=css_path(root),
            is_whole_page=True,
            term=LEARNING_PROGRAM_TERM,
        )
    ]


def program_resource_id(
    occurrence: Occurrence, page: Page, catalog_id: str
) -> str | None:
    identifier = program_identifier(page)
    if identifier is None:
        return None
    return f"{catalog_id}_{identifier}"


LEARNING_PROGRAM = CtdlClass(
    term=LEARNING_PROGRAM_TERM,
    page_label=None,
    occurrences=program_occurrences,
    resource_id=program_resource_id,
)
