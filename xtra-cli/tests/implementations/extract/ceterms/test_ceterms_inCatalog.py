"""ceterms:inCatalog, read from a course or a learning program: the catalog
page that lists it.

Every golden value the Golden Dataset Studio's reviewers approved on the
five academic catalogs is the address the course's or the learning
program's page was crawled from.
"""

from __future__ import annotations

from extract_doubles import program_page

from implementations.discover_dom import parse
from implementations.extract.ceterms.ceterms_inCatalog import (
    PROPERTY,
    READERS,
    STRATEGY_PAGE_URL,
    read,
)
from implementations.extract_course import course_occurrences
from implementations.extract_learning_program import program_occurrences
from implementations.extract_run import REASON_NO_CANDIDATE, Page

LISTING = """
<html><body><div class="courseblock">
  <p class="courseblocktitle"><strong>ACCT 101. Accounting I. 3 Hours.</strong></p>
  <p class="courseblockdesc">Principles of accounting.</p>
</div><div class="courseblock">
  <p class="courseblocktitle"><strong>ACCT 102. Accounting II. 3 Hours.</strong></p>
  <p class="courseblockdesc">More accounting.</p>
</div></body></html>
"""


def _page(url: str, html: str = LISTING) -> Page:
    return Page(stem="s", url=url, soup=parse(html), platform="", profile={})


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:inCatalog"


def test_course_supports_naive_and_openai() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


def test_learning_program_supports_all_three_strategies() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


def test_every_course_on_a_page_is_in_that_page() -> None:
    url = "https://catalog.example.edu/undergraduate/courses-az/acct/"
    page = _page(url)
    readings = [read(o, page) for o in course_occurrences(page)]
    assert len(readings) == 2
    assert {r.value for r in readings} == {url}
    assert {r.strategy for r in readings} == {STRATEGY_PAGE_URL}


def test_the_address_is_kept_as_crawled_query_and_all() -> None:
    url = "https://catalog.example.edu/preview_course_nopop.php?catoid=42&coid=131076"
    page = _page(url)
    (occurrence, *_) = course_occurrences(page)
    assert read(occurrence, page).value == url


def test_a_canonical_link_does_not_replace_the_crawled_address() -> None:
    html = LISTING.replace(
        "<html>",
        '<html><head><link rel="canonical" href="https://catalog.example.edu/2019/acct/"></head>',
    )
    url = "https://catalog.example.edu/2026/acct/"
    page = _page(url, html)
    (occurrence, *_) = course_occurrences(page)
    assert read(occurrence, page).value == url


def test_a_page_with_no_address_has_none() -> None:
    page = _page("")
    (occurrence, *_) = course_occurrences(page)
    reading = read(occurrence, page)
    assert reading.value is None
    assert reading.reason == REASON_NO_CANDIDATE


def test_a_learning_program_is_in_its_own_page() -> None:
    page = program_page("acalog-program-overview")
    (occurrence,) = program_occurrences(page)
    reading = read(occurrence, page)
    assert reading.value == page.url
    assert reading.strategy == STRATEGY_PAGE_URL
