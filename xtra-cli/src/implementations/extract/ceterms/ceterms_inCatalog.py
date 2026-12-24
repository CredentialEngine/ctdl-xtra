"""ceterms:inCatalog, read from a ceterms:Course or a ceterms:LearningProgram:
the address of the catalog page that lists it.

https://credreg.net/ctdl/terms/inCatalog, "An inventory or listing of
resources that includes this resource."

An academic catalog is that listing, so a course's inCatalog is the page
it was crawled from: its own page (eLumen, Acalog) or the page that lists
it with others (CourseLeaf, CurriQunet). The Golden Dataset Studio's rule
takes the same value (`source: page_url`), and Jared's review of the five
academic catalogs (Nov 2026) put inCatalog in place of subjectWebpage for
them: every golden value is the page's address as crawled.

The address is written exactly as the crawl recorded it, never rebuilt
from the page's markup (a canonical link or `og:url` can name another
year's catalog).

A learning program is read the same way: its inCatalog is the address of
its own page, as every golden learning program value is.
"""

from __future__ import annotations

from implementations.extract_claude import claude_reader
from implementations.extract_openai import openai_reader
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    Occurrence,
    Page,
    Reading,
    naive_reader,
)

PROPERTY = "ceterms:inCatalog"
STRATEGY_PAGE_URL = "page_url"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The address of the page the course or learning program is listed
    on."""
    url = page.url.strip()
    if not url:
        return Reading(
            value=None,
            raw_text=None,
            strategy=STRATEGY_PAGE_URL,
            css_path=occurrence.css_path,
            reason=REASON_NO_CANDIDATE,
        )
    return Reading(
        value=url,
        raw_text=url,
        strategy=STRATEGY_PAGE_URL,
        css_path=occurrence.css_path,
    )


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            url_only=True,
        ),
        "claude": claude_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            url_only=True,
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            url_only=True,
        ),
        "claude": claude_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            url_only=True,
        ),
    },
    "ceterms:Credential": {
        "openai": openai_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "Copy the exact string from the top-level url field of the input "
            "JSON into both value and evidence. Preserve the complete URL, "
            "including its query parameters and their order. Do not return a "
            "catalog name, title, year, domain, base URL or any other value. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
    },
}
