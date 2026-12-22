"""Cut a course block down to its requisite lines

The model sees the course's first line (its title, for context) plus every line that states a requisite,
instead of the whole block with its descriptions, outcomes and hour tables. The same function runs in
training and in production, so the model always sees text cut the same way. The full block stays in the
data (`source_block`) for reference.
"""

import re

# A line that states a requisite: a requisite heading, a WVU-style PR/CONC code, or concurrency wording.
REQUISITE = re.compile(
    r"requisite|pre-?req|co-?req|\bPR\b|\bCONC\b|\bCR\b:|concurren|requisites?:"
    r"|completion of or concurrent|may be taken concurrently|enrollment in or completion|in conjunction with"
    # A concurrent requirement without "concurrent" (decision log 2026-12-18): "must be taken with X",
    # "students enrolled in X should also enroll in Y".
    r"|(must|should) be taken (concurrently )?with|(must|should) also (enroll|register)",
    re.IGNORECASE,
)
# Recommended preparation and enrollment limitations (decision log 2026-12-15): labeled `recommends` and
# `entryCondition`, so the model sees them like requisites.
NOT_REQUIRED = r"Advisory|Advisories|Recommended(?: Prep(?:aration)?)?|Limitations? (?:on|to) Enrollment"
# A heading on its own line whose value follows on the next lines ("Prerequisite" / "ECE 1011").
HEADING = re.compile(
    r"^\s*(Prerequisites?(\(s\))?|Corequisites?(\(s\))?|Co-Requisites?|Pre/Corequisites?|Requisites?"
    r"|Prerequisite or Corequisite|Prerequisites? & Notes|Prerequisite Courses?|Concurrent PR|PR|CONC"
    rf"|Additional Requisite Information|{NOT_REQUIRED})"
    r"\s*:?\s*$",
    re.IGNORECASE,
)
# An inline recommended-preparation or limitation line ("Advisory: MUSA 131 F", "Recommended Prep: ENGN 10B",
# MVC's "Limitation on Enrollment (e.g. Performance tryout or audition): ...").
NOT_REQUIRED_LINE = re.compile(
    rf"^\s*({NOT_REQUIRED})\s*(\([^)]*\))?\s*:", re.IGNORECASE
)
# Lines that end a heading's value: the next section of the page.
SECTION_END = re.compile(
    r"^\s*(Toggle"
    r"|Transfer\w*|Repeatab\w*|Grading|Units|Hours|Credits?|Course Designation|Repeatable|Last Taught|Learning Outcomes"
    r"|Description|Lecture|Lab|Typically Offered|Grade Mode|Contact Hours|Semesters Offered)\b",
    re.IGNORECASE,
)
# A heading's value can be a long Coursedog rule tree; it ends at the next section, an hours/credits line,
# or a line of prose.
MAX_VALUE_LINES = 60
HOURS = re.compile(
    r"^\s*\d+(\.\d+)?\s*(Credit|Unit|Hour|Lecture|Lab)", re.IGNORECASE
)
MAX_VALUE_LINE_CHARS = 200
# Lines that continue an inline "Prerequisite: ..." (MVC lists one requirement per line).
CONTINUATION = re.compile(
    r"^\s*(Students must|Must |Current |Proof of)", re.IGNORECASE
)


def requisite_text(block):
    """The block's first line plus its requisite lines, in their original order."""
    lines = [line.rstrip() for line in block.split("\n")]
    keep = {0}
    i = 1
    while i < len(lines):
        line = lines[i]
        if HEADING.match(line):
            keep.add(i)
            j = i + 1
            while (
                j < len(lines)
                and j <= i + MAX_VALUE_LINES
                and not SECTION_END.match(lines[j])
                and not HOURS.match(lines[j])
                and (
                    len(lines[j]) <= MAX_VALUE_LINE_CHARS
                    or REQUISITE.search(lines[j])
                )
            ):
                keep.add(j)
                j += 1
            i = j
            continue
        if REQUISITE.search(line) or NOT_REQUIRED_LINE.match(line):
            keep.add(i)
            while i + 1 < len(lines) and CONTINUATION.match(lines[i + 1]):
                i += 1
                keep.add(i)
        i += 1
    return "\n".join(lines[k] for k in sorted(keep) if lines[k].strip())
