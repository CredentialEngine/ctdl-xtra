"""Input normalization (decision log 2026-12-12, run 8).

`model_input(block)` is what the model sees: the block's characters cleaned up, its requisite headings in
one spelling each, shorthand course lists written out, each requisite heading on its own line, then cut to
the requisite lines (requisite_text) and each line trimmed to its requisite sentences. The same steps run in training and serving.

Anything the model copies verbatim (course codes, conditions, descriptions) has to match the normalized
input, so `normalize_label` applies the same character, heading and shorthand steps to every label string.
"""

import re
import unicodedata

from .requisite_text import REQUISITE, requisite_text

# --- characters -------------------------------------------------------------------

CHARACTERS = {
    " ": " ",  # no-break space
    " ": " ",
    " ": " ",
    "\u200b": "",  # zero-width space
    "‌": "",
    "‍": "",
    "﻿": "",
    "‐": "-",
    "‑": "-",
    "‒": "-",
    "–": "-",  # en dash
    "—": "-",  # em dash
    "−": "-",
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
    "…": "...",
    # Cyrillic letters that look like Latin ones (they turn up inside course codes)
    "а": "a",
    "е": "e",
    "о": "o",
    "р": "p",
    "с": "c",
    "х": "x",
    "А": "A",
    "В": "B",
    "Е": "E",
    "К": "K",
    "М": "M",
    "Н": "H",
    "О": "O",
    "Р": "P",
    "С": "C",
    "Т": "T",
    "Х": "X",
}
_CHARACTERS = str.maketrans(CHARACTERS)


def clean_characters(text):
    """NFKC (e.g. the Greek question mark that looks like ';' becomes ';'), then plain dashes, quotes, spaces."""
    return unicodedata.normalize("NFKC", text).translate(_CHARACTERS)


# --- headings ---------------------------------------------------------------------

PREREQUISITE, COREQUISITE, EITHER = (
    "Prerequisite",
    "Corequisite",
    "Prerequisite or Corequisite",
)
# Spelling -> canonical heading. Ambiguous or non-requisite headings ("Requisites", "Additional Requisite
# Information", "Concurrent", "Recommended ...", "Prerequisite Check Method") are left as written.
HEADINGS = {
    EITHER: [
        "Prerequisite(s) or Corequisite(s)",
        "Prerequisite and/or Corequisite",
        "Prerequisite or Co-requisite",
        "Prerequisite or Corequisite",
        "Prerequisite/Corequisite",
        "Pre/co-requisite(s)",
        "Pre- or Corequisite",
        "Pre- or Co-Reqs",
        "Pre/Corequisite",
        "Concurrent PR",
        "PR or CONC",
        "PR or Conc",
        "PR or CR",
    ],
    COREQUISITE: [
        "Co-Requisite(s)",
        "Co-requisite(s)",
        "Corequisite Courses",
        "Corequisite(s)",
        "Corequisites",
        "Co-requisite",
        "Corequisite",
        "Co-req",
        "Coreq",
    ],
    PREREQUISITE: [
        "Prerequisites & Notes",
        "Prerequisite Courses",
        "Prerequisites(s)",
        "Prerequisite(s)",
        "Prerequisites",
        "Prerequisite",
        "Pre-req",
        "PR",
    ],
}
_UPPERCASE_ONLY = {
    "PR",
    "PR or CONC",
    "PR or Conc",
    "PR or CR",
    "Concurrent PR",
}  # "pr" in prose is not a heading
_VARIANTS = sorted(
    (
        (v, canonical)
        for canonical, spellings in HEADINGS.items()
        for v in spellings
    ),
    key=lambda pair: -len(pair[0]),
)
# A heading: at the start of a line or after a sentence/clause break, then ":" or the end of the line.
_HEADING = re.compile(
    r"(?m)(^|(?<=[.;(] )|(?<=\band ))("
    + "|".join(
        f"(?i:{re.escape(v)})" if v not in _UPPERCASE_ONLY else re.escape(v)
        for v, _ in _VARIANTS
    )
    + r")\s*(:|$)"
)
_CANONICAL = {v.lower(): c for v, c in _VARIANTS}


def standard_headings(text):
    def replace(match):
        variant = match.group(2)
        if (
            variant.lower() in {v.lower() for v in _UPPERCASE_ONLY}
            and variant not in _UPPERCASE_ONLY
        ):
            return match.group(0)  # lowercase "pr" etc.
        return f"{match.group(1)}{_CANONICAL[variant.lower()]}:"

    return _HEADING.sub(replace, text)


# --- one heading per line (2026-12-13) ----------------------------------------------

# WVU writes several requisite types in one sentence: "Prerequisite: A and Prerequisite or Corequisite: B",
# "Prerequisite: A and Coreq: B", "Prerequisite: Corequisite of B". After standard_headings each heading has
# one spelling; a heading that follows "and", "." or ";" mid-line starts a new line, so every line has one type.
# The joining word stays at the end of the line: some grade descriptions run across the heading
# ("NSG 312 and NSG 320 and Prerequisite or Corequisite: NSG 411 with a minimum grade of C-") and must stay
# verbatim apart from whitespace.
_MIDLINE_HEADING = re.compile(
    r"(?P<join>,? and|[.;])[ \t]+(?=(?:Prerequisite or Corequisite|Corequisite|Prerequisite):)"
)
_COREQUISITE_OF = re.compile(r"\bPrerequisite:\s*Corequisite of\s+")


_ANY_HEADING = re.compile(
    r"(?:Prerequisite or Corequisite|Corequisite|Prerequisite):"
)


def split_headings(text):
    """Split only at a second heading: text before a line's first heading (description prose, "Open to
    majors only.") stays on the heading's line, where requisite_text keeps it."""
    text = _COREQUISITE_OF.sub("Corequisite: ", text)
    lines = []
    for line in text.split("\n"):
        first = _ANY_HEADING.search(line)
        start = first.end() if first else len(line)
        lines.append(
            line[:start]
            + _MIDLINE_HEADING.sub(
                lambda m: m.group("join") + "\n", line[start:]
            )
        )
    return "\n".join(lines)


# --- shorthand course lists ---------------------------------------------------------

# "MATH 319, 320, or 376" / "CHEM 1113 and 1111" / "COMP SCI 367 or 400": a subject, a number, then
# more bare numbers joined by commas, "or" or "and".
_LIST = re.compile(
    r"\b(?P<subject>[A-Z][A-Z&/]*(?: [A-Z][A-Z&/]*)*) (?P<first>\d{2,5}[A-Z]?)"
    r"(?P<rest>(?:,? (?:or |and )?\d{2,5}[A-Z]?\b)+)"
)
_NUMBER = re.compile(r"\b(\d{2,5}[A-Z]?)\b")


def expand_shorthand(text):
    def replace(match):
        subject = match.group("subject")
        rest = _NUMBER.sub(
            lambda m: f"{subject} {m.group(1)}", match.group("rest")
        )
        return f"{subject} {match.group('first')}{rest}"

    return _LIST.sub(replace, text)


# --- sentences ----------------------------------------------------------------------

ABBREVIATIONS = {
    "dept",
    "inst",
    "no",
    "st",
    "approx",
    "e.g",
    "i.e",
    "vs",
    "etc",
    "jr",
    "sr",
    "dr",
    "u.s",
    "min",
}
_BREAK = re.compile(
    r"(?:(?<=[.!?])|(?<=[.!?]\)))\s+(?=[A-Z(\[])"
)  # also after ".)"


def sentences(line):
    """Split a line at sentence ends, but not after an abbreviation ("Dept. of ...")."""
    parts, start = [], 0
    for m in _BREAK.finditer(line):
        before = (
            line[start : m.start()].rstrip(".!?)").rsplit(" ", 1)[-1].lower()
        )
        if before in ABBREVIATIONS:
            continue
        parts.append(line[start : m.start()])
        start = m.end()
    parts.append(line[start:])
    return parts


# A sentence worth keeping even without a requisite word: it names a course or a typical requirement
# ("Audition required.", "Satisfactory physical examination by a physician ...", "Current CPR card ...").
COURSE_CODE = re.compile(
    r"\b[A-Z][A-Z&/]*(?: [A-Z][A-Z&/]*)*[ -]?[A-Z]?\d{2,5}[A-Z]{0,2}\b"
)
REQUIREMENT = re.compile(
    r"consent|permission|approv|standing|placement|audition|admi(ssion|tted)|licen[sc]e|certif|card\b"
    r"|examination|declared|major|enrolled|eligib|cast in|equivalent|grade of|minimum grade|restricted|only available"
    r"|recommended|encouraged|advisory|advised|limited to",
    re.IGNORECASE,
)


def trim_sentences(cut):
    """Keep the title line whole; in the other lines drop sentences that are plain description prose."""
    lines = cut.split("\n")
    kept = [lines[0]]
    for line in lines[1:]:
        parts = [
            p
            for p in sentences(line)
            if REQUISITE.search(p)
            or COURSE_CODE.search(p)
            or REQUIREMENT.search(p)
        ]
        kept.append(" ".join(parts) if parts else line)
    return "\n".join(kept)


# --- the whole pipeline ---------------------------------------------------------------


def normalize_text(text):
    """The character, heading and shorthand steps: applied to both input blocks and label strings."""
    return expand_shorthand(standard_headings(clean_characters(text)))


def model_input(block):
    return trim_sentences(requisite_text(split_headings(normalize_text(block))))


def normalize_label(node):
    """The label with normalize_text applied to every course, condition and description string."""
    if isinstance(node, dict):
        return {
            k: normalize_label(v) if k != "class" else v
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [normalize_label(v) for v in node]
    if isinstance(node, str):
        return normalize_text(node)
    return node
