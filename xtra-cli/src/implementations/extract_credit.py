"""A course's credits, read once and shared by the four creditValue
extractors: schema:value, schema:minValue, schema:maxValue and
ceterms:creditUnitType.

https://credreg.net/ctdl/terms/creditValue, a ceterms:ValueProfile. The
credit text is found inside the course's own occurrence, then split:

    "3 Credit hours"        value 3                unit "Credit hours"
    "1-4 Credit hours"      min 1, max 4           unit "Credit hours"
    "3,4 Hours."            min 3, max 4           unit "Hours"
    "Three credit hours."   value 3                unit "credit hours"
    "(1.0-3.0)"             min 1, max 3           unit "credit" (CurriQunet)

A choice ("3,4 Hours", "Two or three credit hours") is a range, as the
golden data has it (Jared, Dec 2026). Numbers keep their fraction (0.5,
2.5); a whole number is an int ("3.0" is 3). The text as printed is kept
in `printed`, so nothing is lost.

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
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import Tag

from implementations.extract_platform import CREDIT_SELECTORS
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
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
    """A course's credits: one value, or a range from min to max."""

    printed: str
    value: int | float | None
    min: int | float | None
    max: int | float | None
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
    numbers = [credit_number(n) for n in NUM_RE.findall(amount)]
    if not unit:
        unit = UNIT_WITHOUT_WORD.get(page.platform)
    single = len(numbers) == 1
    return CreditReading(
        printed=printed,
        value=numbers[0] if single else None,
        min=None if single else numbers[0],
        max=None if single else numbers[-1],
        unit=unit or None,
        strategy=strategy,
    )


def read_part(occurrence: Occurrence, page: Page, part: str) -> Reading:
    """One part of the course's credits ("value", "min", "max" or "unit")
    as a Reading, with the credit text as printed in raw_text."""
    credits = course_credits(occurrence, page)
    if credits is None:
        return Reading(None, None, "", occurrence.css_path, REASON_NO_CANDIDATE)
    value = getattr(credits, part)
    reason = ""
    if value is None:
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
