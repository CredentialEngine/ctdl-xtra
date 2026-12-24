"""A course's credits, read once and shared by the four creditValue
extractors: schema:value, schema:minValue, schema:maxValue and
ceterms:creditUnitType.

https://credreg.net/ctdl/terms/creditValue, a ceterms:ValueProfile. The
credit text is found inside the course's own occurrence, then split:

    "3 Credit hours"        value "3"              unit "Credit hours"
    "1-4 Credit hours"      min "1", max "4"       unit "Credit hours"
    "3,4 Hours."            min "3", max "4"       unit "Hours"
    "Three credit hours."   value "Three"          unit "credit hours"
    "(1.0-3.0)"             min "1.0", max "3.0"   unit "credit" (CurriQunet)

A choice ("3,4 Hours", "Two or three credit hours") is a range, as the
golden data has it (Jared, Dec 2026). Each amount is kept verbatim, as
printed: "Three" stays "Three" and "3.0" stays "3.0". The scorer compares
amounts as numbers (`credit_number`). The whole credit text as printed is
kept in `printed`.

The text is looked for in this order, first hit wins:

1. `platform_spot`: the element the platform prints credits in
   (`CREDIT_SELECTORS`): CourseLeaf span.credits, eLumen's header line,
   CurriQunet's parentheses.
2. `title_tail`: CourseLeaf's title ending "N Hours." (WVU).
3. `amount_unit`: a number and a credit word anywhere in the course:
   "4 Units", "Three credit hours", "5 Credit(s)".
4. `label`: a credit label and a number: "Credit(s): 3", "Credits 1",
   "Credits Hours: 3", "credits | 3".
5. `amount_hours`: a number and "hours" anywhere in the course. This can
   read contact hours ("Lecture three hours"); a miss there is accepted.

A ceterms:LearningProgram's credits are the whole program's total, split
the same way (`learning_program_credits`):

    "A minimum of 120 credit hours are required"  value "120"  "credit hours"
    "Total Credit Hours 32-36"                    min "32", max "36"
    "Total : 9.5" under a "UNITS" column          value "9.5"  "UNITS"
    "requires 30-33 credit hours"                 min "30", max "33"
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import Comment, NavigableString, Tag

from implementations.extract_learning_program import LEARNING_PROGRAM_TERM
from implementations.extract_platform import CREDIT_SELECTORS
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    UNPRINTED,
    Occurrence,
    Page,
    Reading,
    printed_text,
)

STRATEGY_PLATFORM_SPOT = "platform_spot"
STRATEGY_TITLE_TAIL = "title_tail"
STRATEGY_AMOUNT_UNIT = "amount_unit"
STRATEGY_LABEL = "label"
STRATEGY_AMOUNT_HOURS = "amount_hours"

# Credits were found, but not this part: a range has no single value, and
# a single value has no min or max.
REASON_RANGE = "credits_are_a_range"
REASON_SINGLE = "credits_are_one_value"
# A noncredit program's total is clock hours: its unit is read, and no
# amount is a credit value.
REASON_CLOCK_HOURS = "total_is_clock_hours"

# CurriQunet prints "(3.0)" with no word; its golden unit is "credit".
UNIT_WITHOUT_WORD = {"curriqunet": "credit"}

# A credit amount is never this big; a bigger number is a course number
# ("LAWW 65863 Credits Hours: 3") or contact hours ("420 hours").
MAX_CREDITS = 50

NUMBER_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
_WORDS = "|".join(NUMBER_WORDS)
_NUM = rf"(?:\d+(?:\.\d+)?|\.\d+|(?:{_WORDS})\b)"
_SEP = r"\s*(?:,\s*(?:or\s+)?|\bor\b|\bto\b|-|–|—)\s*"
_AMOUNT = rf"{_NUM}(?:{_SEP}{_NUM})*"
_CREDIT_WORD = (
    r"(?:semester\s+|quarter\s+)?"
    r"(?:credit\s+hours?|credits?\s+hours?|credit\(s\)|unit\(s\)|credits?|units?)"
)
_ANY_WORD = rf"(?:{_CREDIT_WORD}|hours?)"
# Not followed by ":" (nor "(s):", "Hours:"): that makes it a label.
_NOT_A_LABEL = r"(?![a-z(])(?!\s*(?:hours?\s*)?:)"

NUM_RE = re.compile(_NUM, re.IGNORECASE)
AMOUNT_UNIT_RE = re.compile(
    rf"(?<![\d.])({_AMOUNT})\s*({_CREDIT_WORD}){_NOT_A_LABEL}", re.IGNORECASE
)
AMOUNT_HOURS_RE = re.compile(
    rf"(?<![\d.])({_AMOUNT})\s*({_ANY_WORD}){_NOT_A_LABEL}", re.IGNORECASE
)
LABEL_RE = re.compile(
    r"((?:credit\(s\)|credits?\s+hours?|credit\s+hours?|credits?"
    rf"|units?|semester\s+hours?))\s*[:|]?\s*({_AMOUNT})(?![\d.])",
    re.IGNORECASE,
)
TITLE_TAIL_RE = re.compile(
    rf"\.\s+({_NUM}(?:\s*[-,]\s*{_NUM})?)\s+(Hours?|Credits?|Units?)\.?\s*$",
    re.IGNORECASE,
)
PARENTHESES_RE = re.compile(rf"\(\s*({_AMOUNT})\s*\)")


@dataclass(frozen=True)
class CreditReading:
    """Credits: one value, or a range from min to max, each as printed."""

    printed: str
    value: str | None
    min: str | None
    max: str | None
    unit: str | None
    strategy: str


def credit_number(text: object) -> int | float | None:
    """The number a credit amount prints: "3" and "3.0" are 3, ".5" is 0.5,
    "Three" is 3. None for anything else."""
    if isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        number = float(text)
    else:
        word = str(text).strip().lower()
        if word in NUMBER_WORDS:
            return NUMBER_WORDS.index(word)
        try:
            number = float(word)
        except ValueError:
            return None
    return int(number) if number.is_integer() else number


def course_credits(occurrence: Occurrence, page: Page) -> CreditReading | None:
    """The course's credits, or None when it prints none we can find."""
    found = _platform_spot(occurrence, page) or _title_tail(occurrence)
    if found is None:
        found = _in_text(_text(occurrence.element))
    if found is None:
        return None
    strategy, printed, amount, unit = found
    amounts = NUM_RE.findall(amount)
    if not unit:
        unit = UNIT_WITHOUT_WORD.get(page.platform)
    single = len(amounts) == 1
    return CreditReading(
        printed=printed,
        value=amounts[0] if single else None,
        min=None if single else amounts[0],
        max=None if single else amounts[-1],
        unit=unit or None,
        strategy=strategy,
    )


def read_part(occurrence: Occurrence, page: Page, part: str) -> Reading:
    """One part of the course's or the learning program's credits
    ("value", "min", "max" or "unit") as a Reading, with the credit text
    as printed in raw_text. The occurrence's class says which."""
    if occurrence.term == LEARNING_PROGRAM_TERM:
        credits = learning_program_credits(occurrence, page)
    else:
        credits = course_credits(occurrence, page)
    if credits is None:
        return Reading(None, None, "", occurrence.css_path, REASON_NO_CANDIDATE)
    value = getattr(credits, part)
    reason = ""
    if value is None and credits.strategy == STRATEGY_CLOCK_HOURS:
        reason = REASON_CLOCK_HOURS
    elif value is None:
        reason = REASON_RANGE if part == "value" else REASON_SINGLE
    return Reading(
        value, credits.printed, credits.strategy, occurrence.css_path, reason
    )


def _platform_spot(occurrence: Occurrence, page: Page):
    for selector in CREDIT_SELECTORS.get(page.platform, ()):
        spot = occurrence.element.select_one(selector)
        if spot is None and occurrence.is_whole_page:
            spot = page.soup.select_one(selector)
        if spot is None:
            continue
        text = _text(spot)
        match = AMOUNT_HOURS_RE.search(text)
        if match and _plausible(match.group(1)):
            return (
                STRATEGY_PLATFORM_SPOT,
                match.group(0),
                match.group(1),
                match.group(2),
            )
        match = PARENTHESES_RE.search(text)
        if match and _plausible(match.group(1)):
            return STRATEGY_PLATFORM_SPOT, match.group(0), match.group(1), ""
    return None


def _title_tail(occurrence: Occurrence):
    title = occurrence.element.select_one(".courseblocktitle")
    if title is None:
        return None
    match = TITLE_TAIL_RE.search(_text(title))
    if match is None:
        return None
    return (
        STRATEGY_TITLE_TAIL,
        match.group(0).lstrip(". "),
        match.group(1),
        match.group(2),
    )


def _in_text(text: str):
    for strategy, regex, amount_group, unit_group in (
        (STRATEGY_AMOUNT_UNIT, AMOUNT_UNIT_RE, 1, 2),
        (STRATEGY_LABEL, LABEL_RE, 2, 1),
        (STRATEGY_AMOUNT_HOURS, AMOUNT_HOURS_RE, 1, 2),
    ):
        for match in regex.finditer(text):
            if _plausible(match.group(amount_group)):
                return (
                    strategy,
                    match.group(0),
                    match.group(amount_group),
                    match.group(unit_group),
                )
    return None


def _plausible(amount: str) -> bool:
    """Every number in it could be a count of credits."""
    numbers = [credit_number(n) for n in NUM_RE.findall(amount)]
    return bool(numbers) and all(
        n is not None and n <= MAX_CREDITS for n in numbers
    )


def _text(tag: Tag) -> str:
    return " ".join(printed_text(tag).split())


# --- a learning program's credits ---------------------------------------------

# The words a program's total is counted in, as printed: "credit hours",
# "graduate semester hours", "semester units", "credit-hour", "hours".
# "credit hours" is never read as "credit" alone.
_PROGRAM_UNIT = (
    r"(?:(?:graduate|undergraduate|semester|quarter)\s+)*"
    r"(?:credit[\s-]hours?|credits?|units?|hours?)\b(?![\s-]+hours?\b)"
)
# One number or a range: "120", "18.0", "30-33", "32 to 36", "18.0- 22.0".
_PROGRAM_NUMBER = r"\d+(?:\.\d+)?"
_PROGRAM_AMOUNT = (
    rf"(?<![\d.\-–]){_PROGRAM_NUMBER}"
    rf"(?:\s*(?:-|–|—|\bto\b)\s*{_PROGRAM_NUMBER})?(?![\d.])"
)
# A unit that counts a part: "9 hours of art history", "6 hours in the
# major", "400 hours in an internship". Not "17-20 hours of coursework" or
# "15 credit hours of courses", which are the whole.
_NOT_A_PART = (
    r"(?!\s+(?:(?:of|in|from|at|with|chosen|selected)\b"
    r"(?!\s+(?:graduate\s+)?(?:coursework|course\s+work|courses|study)\b)))"
)

# A program's total is never this big; a bigger number is a count of
# clock hours ("1020.0 hours") or a course number.
MAX_PROGRAM_CREDITS = 300


def _statement(pattern: str) -> re.Pattern[str]:
    return re.compile(
        pattern.format(
            amount=rf"(?P<amount>{_PROGRAM_AMOUNT})",
            unit=rf"(?P<unit>{_PROGRAM_UNIT})",
        ),
        re.IGNORECASE,
    )


# A sentence that says what the whole program requires: "A minimum of 120
# credit hours are required for this major". It outranks every other total.
REQUIRED_TOTAL_RES = (
    _statement(
        r"\b(?:a\s+minimum\s+(?:total\s+)?of|at\s+least)\s+{amount}\s+{unit}"
        r"\s+(?:are|is)\s+required\s+(?:for|to\s+(?:complete|earn|graduate))"
    ),
)
# Sentences that state a total: "Students must earn at least 120 credit
# hours", "must complete 60 semester units", "120 minimum total hours",
# "128 Credit Hours Total", "a total of 121-123 hours", a heading's
# "(Total 122 - 126.5)". A page states the total of a part this way too
# ("must complete 73 credit hours" of music, "Required Courses (Total
# 68)"), so these and the total lines are read together, and the largest
# is the whole program's.
TOTAL_STATEMENT_RES = tuple(
    _statement(pattern)
    for pattern in (
        (
            r"\bmust\s+(?:earn|complete)\s+(?:a\s+minimum\s+of\s+|at\s+least\s+)?"
            r"{amount}\s+{unit}(?!\s+(?:from|in|with|chosen|selected)\b)"
        ),
        r"\b{amount}\s+(?:minimum\s+)?total\s+(?:minimum\s+)?{unit}",
        r"\b{amount}\s+{unit}\s+total\b",
        r"\btotal\s+of\s+{amount}\s+{unit}" + _NOT_A_PART,
        r"\(\s*total\s*:?\s*{amount}(?:\s+{unit})?\s*\)",
    )
)
# Sentences saying what the program requires or consists of, read with
# the totals above: "The degree requires a minimum of 32 credit hours",
# "consists of 30 hours", "is earned by taking at least 9 credit hours",
# "is a 12 credit-hour certificate", "Program Requirements (36 hours)".
REQUIRES_STATEMENT_RES = tuple(
    _statement(pattern)
    for pattern in (
        r"\brequires?\s+(?:the\s+(?:successful\s+)?completion\s+of\s+)?"
        r"(?:a\s+minimum\s+of\s+|at\s+least\s+|a\s+total\s+of\s+)?"
        r"{amount}\s+{unit}" + _NOT_A_PART,
        r"\bwill\s+complete\s+{amount}\s+{unit}" + _NOT_A_PART,
        (
            r"\bearned\s+by\s+(?:taking|completing)\s+(?:a\s+minimum\s+of\s+"
            r"|at\s+least\s+)?{amount}\s+{unit}"
        ),
        r"\bprogram\s+requirements\s*\(\s*{amount}\s+{unit}\s*\)",
        r"\bconsists?\s+of\s+(?:a\s+minimum\s+of\s+|at\s+least\s+)?"
        r"{amount}\s+{unit}" + _NOT_A_PART,
        r"\bis\s+an?\s+{amount}[\s-]{unit}",
    )
)
# The total line of a requirements list or a plan, a block of its own:
# "Total Credit Hours 32-36", "Total : 9.5", "Total Hours 120". A
# "Semester Total" doesn't open the block, so it isn't one.
TOTAL_LINE_RE = re.compile(
    rf"Total(?:\s+(?P<unit>{_PROGRAM_UNIT}))?\s*:?\s*"
    rf"(?P<amount>{_PROGRAM_AMOUNT})\s*$",
    re.IGNORECASE,
)
# A column heading that is only a unit: "UNITS", "HOURS".
UNIT_HEADING_RE = re.compile(rf"(?P<unit>{_PROGRAM_UNIT})$", re.IGNORECASE)

# The blocks a program's text is read in, one line each.
PROGRAM_BLOCK_TAGS = frozenset({
    "p", "li", "tr", "dt", "dd", "div", "caption", "table", "ul", "ol",
    "dl", "section", "article", "header", "footer", "br",
    "h1", "h2", "h3", "h4", "h5", "h6",
})  # fmt: skip

STRATEGY_REQUIRED_TOTAL = "required_total"
STRATEGY_TOTAL_STATEMENT = "total_statement"
STRATEGY_TOTAL_LINE = "total_line"
STRATEGY_REQUIRES_STATEMENT = "requires_statement"
STRATEGY_CLOCK_HOURS = "clock_hours"

# A credit total found: its strategy, the text as printed, the amount and
# the unit.
_Found = tuple[str, str, str, "str | None"]


def learning_program_credits(
    occurrence: Occurrence, page: Page
) -> CreditReading | None:
    """The learning program's total credits, or None when the page states
    none we can find.

    1. `required_total`: a sentence saying what the whole program
       requires, the first one.
    2. Otherwise the largest of every other total the page states: the
       sentences that state one (`total_statement`), the total lines of
       its requirements and plans (`total_line`), and the sentences
       saying what it requires or consists of (`requires_statement`). A
       part's total is smaller than the whole's.

    Each is read inside one block (a paragraph, a list item, a table
    row), so a course's hours in one cell and "Total" in the next don't
    read as one statement.
    """
    blocks = _blocks(occurrence.element)
    candidates = _statements(
        blocks, REQUIRED_TOTAL_RES, STRATEGY_REQUIRED_TOTAL
    )
    if candidates:
        candidates = [_full_range(candidates[0], _total_lines(blocks))]
    if not candidates:
        totals = (
            _statements(blocks, TOTAL_STATEMENT_RES, STRATEGY_TOTAL_STATEMENT)
            + _total_lines(blocks)
            + _statements(
                blocks, REQUIRES_STATEMENT_RES, STRATEGY_REQUIRES_STATEMENT
            )
        )
        candidates = [_largest(totals)] if totals else []
    if not candidates:
        return _clock_hours(blocks)
    strategy, printed, amount, unit = candidates[0]
    amounts = re.findall(_PROGRAM_NUMBER, amount)
    single = len(amounts) == 1
    return CreditReading(
        printed=printed,
        value=amounts[0] if single else None,
        min=None if single else amounts[0],
        max=None if single else amounts[-1],
        unit=" ".join(unit.split()) if unit else None,
        strategy=strategy,
    )


def _blocks(root: Tag) -> list[str]:
    """The text, one line per block (a paragraph, a list item, a table
    row, a division), whitespace collapsed. A row's cells stay on one
    line: "Total Credit Hours 32-36"."""
    blocks: list[str] = []
    line: list[str] = []

    def end_line() -> None:
        text = " ".join(" ".join(line).split())
        if text:
            blocks.append(text)
        line.clear()

    def walk(tag: Tag) -> None:
        for child in tag.children:
            if isinstance(child, Tag):
                if child.name in UNPRINTED:
                    continue
                if child.name in PROGRAM_BLOCK_TAGS:
                    end_line()
                    walk(child)
                    end_line()
                else:
                    walk(child)
            elif isinstance(child, NavigableString) and not isinstance(
                child, Comment
            ):
                line.append(str(child))

    walk(root)
    end_line()
    return blocks


def _statements(
    blocks: list[str], patterns: tuple[re.Pattern[str], ...], strategy: str
) -> list[_Found]:
    """Every match of the patterns, in the patterns' order, then the
    page's."""
    found: list[_Found] = []
    for pattern in patterns:
        for block in blocks:
            for match in pattern.finditer(block):
                if _plausible_total(match.group("amount")):
                    found.append(
                        (
                            strategy,
                            match.group(0),
                            match.group("amount"),
                            match.group("unit"),
                        )
                    )
    return found


def _total_lines(blocks: list[str]) -> list[_Found]:
    """Each total line, its unit the words in it, else the first column
    heading above it that is only a unit."""
    found: list[_Found] = []
    for number, block in enumerate(blocks):
        match = TOTAL_LINE_RE.match(block)
        if match is None or not _plausible_total(match.group("amount")):
            continue
        unit = match.group("unit") or _unit_heading(blocks[:number])
        found.append((STRATEGY_TOTAL_LINE, block, match.group("amount"), unit))
    return found


def _full_range(required: _Found, lines: list[_Found]) -> _Found:
    """ "A minimum of 120 hours is required" is the low end of a total the
    plan prints in full ("Total Credit Hours 120-124"): the range, when a
    total line starts where the sentence's minimum is."""
    low = re.findall(_PROGRAM_NUMBER, required[2])
    for line in lines:
        numbers = re.findall(_PROGRAM_NUMBER, line[2])
        if (
            len(low) == 1
            and len(numbers) > 1
            and credit_number(numbers[0]) == credit_number(low[0])
        ):
            return line
    return required


def _clock_hours(blocks: list[str]) -> CreditReading | None:
    """A noncredit program counts clock hours, a total too big to be
    credits ("Total : 1020.0" under an "HOURS" column). Its unit is read;
    the hours are not a credit value, so value, min and max stay empty."""
    for number, block in enumerate(blocks):
        match = TOTAL_LINE_RE.match(block)
        if match is None or not _clock_hour_total(match.group("amount")):
            continue
        unit = match.group("unit") or _unit_heading(blocks[:number])
        if unit:
            return CreditReading(
                printed=block,
                value=None,
                min=None,
                max=None,
                unit=" ".join(unit.split()),
                strategy=STRATEGY_CLOCK_HOURS,
            )
    return None


def _clock_hour_total(amount: str) -> bool:
    numbers = [credit_number(n) for n in re.findall(_PROGRAM_NUMBER, amount)]
    return bool(numbers) and any(
        n is not None and n > MAX_PROGRAM_CREDITS for n in numbers
    )


def _unit_heading(blocks: list[str]) -> str | None:
    for block in blocks:
        heading = UNIT_HEADING_RE.match(block)
        if heading is not None:
            return heading.group("unit")
    return None


def _largest(totals: list[_Found]) -> _Found:
    """The largest total, by the end of its range; the first of equals. A
    total printed with no unit ("(Total 122)") takes the unit the page's
    other totals are counted in."""
    largest = max(totals, key=_upper)
    if largest[3] is None:
        unit = next((found[3] for found in totals if found[3]), None)
        largest = (*largest[:3], unit)
    return largest


def _upper(found: _Found) -> float:
    """The amount's largest number: the end of a range."""
    return float(re.findall(_PROGRAM_NUMBER, found[2])[-1])


def _plausible_total(amount: str) -> bool:
    numbers = [credit_number(n) for n in re.findall(_PROGRAM_NUMBER, amount)]
    return bool(numbers) and all(
        n is not None and 0 < n <= MAX_PROGRAM_CREDITS for n in numbers
    )
