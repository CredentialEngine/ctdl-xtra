"""ceterms:inLanguage, read from a ceterms:Course or a ceterms:LearningProgram:
the language it is taught in, by its English name ("English", "Spanish").

https://credreg.net/ctdl/terms/inLanguage, "The primary language or
languages of the entity, even if it makes use of other languages; e.g., a
course offered in English to teach Spanish would have an inLanguage of
English, while a credential in Quebec could have an inLanguage of both
French and English."

Catalogs rarely say it, so it is looked for in this order, first one found
wins:

1. `stated`: the course says so itself: "The course will be conducted
   entirely in French.", "Course taught in Japanese.", "This course is
   taught in ASL only.", "conducted 90 percent in Spanish". A share of half
   or less is not the primary language. A course about a language is not in
   that language unless it says so: "Japanese Anime & Manga. Taught in
   English."
2. `markup_lang`: the language the markup declares for the course: the
   `lang` of the course's element or the nearest one around it, which on
   most pages is <html lang="en">.
3. `content_language`: a <meta http-equiv="Content-Language"> header.

Never guessed: a course on a page that declares no language has none.

A learning program is read the same way, except that its statement is
looked for only in the opening paragraphs, where the program introduces
itself, and only in a sentence that names the program and no course:
"The program is taught entirely in Spanish." A program page lists its
courses, and "One of the courses must be taught in Spanish" says nothing
of the language of the program.
"""

from __future__ import annotations

import re

from bs4 import Comment, NavigableString, Tag

from implementations.discover_rules import collapse
from implementations.extract_claude import claude_reader
from implementations.extract_learning_program import (
    LEARNING_PROGRAM_TERM,
    opening_prose,
)
from implementations.extract_openai import openai_reader
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    UNPRINTED,
    Occurrence,
    Page,
    Reading,
    naive_reader,
)

PROPERTY = "ceterms:inLanguage"
# The classes it is read from, each a CTDL class the command knows.
STRATEGY_STATED = "stated"
STRATEGY_MARKUP_LANG = "markup_lang"
STRATEGY_CONTENT_LANGUAGE = "content_language"

# A language tag's primary subtag (BCP 47, ISO 639-1) and its English name.
LANGUAGE_NAMES: dict[str, str] = {
    "ar": "Arabic",
    "de": "German",
    "el": "Greek",
    "en": "English",
    "es": "Spanish",
    "fa": "Persian",
    "fil": "Filipino",
    "fr": "French",
    "he": "Hebrew",
    "hi": "Hindi",
    "hy": "Armenian",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "la": "Latin",
    "nl": "Dutch",
    "pl": "Polish",
    "pt": "Portuguese",
    "ru": "Russian",
    "sw": "Swahili",
    "tl": "Tagalog",
    "uk": "Ukrainian",
    "vi": "Vietnamese",
    "zh": "Chinese",
}

# Names a catalog prints for a language other than the one above.
LANGUAGE_ALIASES: dict[str, str] = {
    "american sign language": "American Sign Language",
    "asl": "American Sign Language",
    "cantonese": "Cantonese",
    "farsi": "Persian",
    "mandarin": "Mandarin Chinese",
    "pilipino": "Filipino",
}

_PRINTED_NAMES: dict[str, str] = {
    **{name.lower(): name for name in LANGUAGE_NAMES.values()},
    **LANGUAGE_ALIASES,
}

# "conducted entirely in French", "taught in ASL only", "Course taught
# primarily in Spanish", "conducted 90 percent in Spanish". The verb has to be one that says how the course
# is given, so "readings in Spanish" or "oral practice in Spanish" don't
# count: the course can still be taught in English.
# A sentence about the learning program, not about one of its courses.
PROGRAM_NOUN_RE = re.compile(
    r"\b(?:programs?|degrees?|majors?|minors?|certificates?)\b", re.IGNORECASE
)
COURSE_NOUN_RE = re.compile(r"\bcourses?\b", re.IGNORECASE)
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")

_STATED_RE = re.compile(
    r"\b(?:taught|conducted|offered|delivered|instructed)\s+"
    r"(?:(?:entirely|primarily|mainly|mostly|exclusively|solely|fully|"
    r"completely|only|(?P<percent>\d{1,3})\s*(?:%|percent))\s+)?"
    r"in\s+(?P<language>"
    + "|".join(
        re.escape(name)
        for name in sorted(_PRINTED_NAMES, key=len, reverse=True)
    )
    + r")\b",
    re.IGNORECASE,
)


def _words(element: Tag) -> str:
    """The element's printed text with a space between its strings.

    A course's title and its description are elements side by side, and
    joined as printed they run together: "Advanced SpanishConducted in
    Italian." hides the sentence's first word.
    """
    return collapse(
        " ".join(
            str(node)
            for node in element.descendants
            if isinstance(node, NavigableString)
            and not isinstance(node, Comment)
            and not any(parent.name in UNPRINTED for parent in node.parents)
        )
    )


def tag_language(tag: str) -> str | None:
    """A language tag's English name: "en-US" is English. A tag of a
    language not in the table is kept as written; an empty one is None."""
    tag = tag.strip()
    if not tag:
        return None
    primary = re.split(r"[-_]", tag, maxsplit=1)[0].lower()
    return LANGUAGE_NAMES.get(primary, tag)


def _markup_lang(element: Tag) -> str | None:
    """The `lang` the element has, or the nearest element around it."""
    for tag in (element, *element.parents):
        if not isinstance(tag, Tag):
            continue
        declared = tag.get("lang") or tag.get("xml:lang")
        if isinstance(declared, str) and declared.strip():
            return declared
    return None


def _content_language(page: Page) -> str | None:
    meta = page.soup.find(
        "meta",
        attrs={"http-equiv": re.compile(r"^content-language$", re.IGNORECASE)},
    )
    content = meta.get("content") if isinstance(meta, Tag) else None
    if not isinstance(content, str):
        return None
    # A header may list several; the first is the primary one.
    return content.split(",")[0]


def _stated_text(occurrence: Occurrence) -> str:
    """Where the occurrence may say what it is taught in: all of a
    course, the sentences of a learning program's opening paragraphs that
    are about the program."""
    if occurrence.term == LEARNING_PROGRAM_TERM:
        return " ".join(
            sentence
            for paragraph in opening_prose(occurrence.element)
            for sentence in SENTENCE_END_RE.split(paragraph)
            if PROGRAM_NOUN_RE.search(sentence)
            and not COURSE_NOUN_RE.search(sentence)
        )
    return _words(occurrence.element)


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The course's or the learning program's language, read from inside
    one occurrence, else from what the page's markup declares."""
    match = next(
        (
            found
            for found in _STATED_RE.finditer(_stated_text(occurrence))
            if found.group("percent") is None
            or int(found.group("percent")) > 50
        ),
        None,
    )
    if match is not None:
        return Reading(
            value=_PRINTED_NAMES[match.group("language").lower()],
            raw_text=match.group(0),
            strategy=STRATEGY_STATED,
            css_path=occurrence.css_path,
        )
    for strategy, declared in (
        (STRATEGY_MARKUP_LANG, _markup_lang(occurrence.element)),
        (STRATEGY_CONTENT_LANGUAGE, _content_language(page)),
    ):
        name = tag_language(declared or "")
        if name is not None:
            return Reading(
                value=name,
                raw_text=declared,
                strategy=strategy,
                css_path=occurrence.css_path,
            )
    return Reading(
        value=None,
        raw_text=None,
        strategy="",
        css_path=occurrence.css_path,
        reason=REASON_NO_CANDIDATE,
    )


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the explicitly printed language name or code exactly. Do "
            "not infer it from surrounding text, translate it or convert it "
            "to an ISO code. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "Copy the explicitly printed language name or code exactly. Do "
            "not infer it from surrounding text, translate it or convert it "
            "to an ISO code. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the explicitly printed primary language name or code of "
            "the learning program itself, exactly as written. Ignore the "
            "languages of individual courses, course requirements and "
            "languages studied as subjects. Do not infer the program's "
            "language from surrounding text or the website's language. "
            "Preserve wording, spelling, capitalization, punctuation and "
            "whitespace. Return the value as a string, not a standardized "
            "code. Do not summarize, translate, normalize or convert it. "
            "Return null if the program's language is not explicitly stated.",
        ),
        "claude": claude_reader(
            "Copy the explicitly printed primary language name or code of "
            "the learning program itself, exactly as written. Ignore the "
            "languages of individual courses, course requirements and "
            "languages studied as subjects. Do not infer the program's "
            "language from surrounding text or the website's language. "
            "Preserve wording, spelling, capitalization, punctuation and "
            "whitespace. Return the value as a string, not a standardized "
            "code. Do not summarize, translate, normalize or convert it. "
            "Return null if the program's language is not explicitly stated.",
        ),
    },
    "ceterms:Credential": {
        "openai": openai_reader(
            "Copy the explicitly printed language name or code exactly. Do "
            "not infer it from surrounding text, translate it or convert it "
            "to an ISO code. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "Copy the explicitly printed language name or code exactly. Do "
            "not infer it from surrounding text, translate it or convert it "
            "to an ISO code. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
    },
}
