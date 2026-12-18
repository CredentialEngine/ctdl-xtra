"""LLM page classification, adapted from legacy detectPageType and presence prompts."""

from __future__ import annotations

from bs4 import Tag

from implementations.crawl_challenge import challenge_kind
from implementations.discover_dom import find_main, parse
from implementations.discover_page import PageProfile, page_type_of
from implementations.discover_rules import collapse
from implementations.extract_run import shown
from implementations.openai_llm import OpenAIError, OpenAIReader, object_schema

LABELS = ("Course", "LearningOpportunity", "Credential", "Competency")
PAGE_SHAPES = ("detail", "detail_links", "category_links", "other")
SCHEMA = object_schema(
    {
        "labels": {
            "type": "array",
            "items": object_schema(
                {
                    "label": {"type": "string", "enum": list(LABELS)},
                    "evidence": {"type": "string"},
                }
            ),
        },
        "page_shape": {"type": "string", "enum": list(PAGE_SHAPES)},
    }
)
TASK = """Identify the educational entities actually described in the main content.
Distinguish detail pages (one or many full descriptions), detail links (links
 to individual entities), category links (groups/subjects), and other pages.
Ignore navigation, footers, headers, sidebars, links-only lists and requirement
 tables that merely refer to courses. Prefer the detail when content is mixed.
Course: an educational course with its own description or substantive details.
Credential: an award offered by the institution (degree, certificate, badge,
 diploma, etc.), not a category or unrelated award. LearningOpportunity: a
 learning program not itself presented as an award. Competency: an explicit
 list of skills or learning outcomes gained after completion, not prerequisites,
 tools or technologies used. Competency may coexist with the other labels.
Return each applicable label once with an exact nonempty quotation from the
 supplied content. Do not label a course or credential solely from a link.
If the page is unrelated or only a links page, return no labels. Never guess."""


def visible_content(root: Tag) -> str:
    """Text with line boundaries retained, without site furniture or hidden tags."""
    from bs4 import Comment, NavigableString

    return "\n".join(
        str(node).strip()
        for node in root.descendants
        if isinstance(node, NavigableString)
        and not isinstance(node, Comment)
        and str(node).strip()
        and isinstance(node.parent, Tag)
        and shown(node.parent)
        and not any(
            p.name in {"script", "style", "template", "noscript", "head", "svg"}
            for p in node.parents
        )
    )


def classify(
    profile: PageProfile,
    html: str,
    reader: OpenAIReader,
    *,
    representation=None,
) -> None:
    """Replace only semantic labels; retain structural measurements and reports."""
    soup = parse(html)
    root = find_main(soup) or soup.body or soup
    text = visible_content(root)
    if (
        not text
        or (profile.http_status or 0) >= 400
        or challenge_kind(None, None, html) is not None
    ):
        profile.labels = []
        profile.rules_fired = {}
        profile.page_type = page_type_of([])
        profile.openai_page_shape = "other"
        return
    from implementations.page_stage import complete_with_representation

    result = complete_with_representation(
        reader,
        TASK,
        {
            "url": profile.final_url,
            "title": profile.title,
            "content": text,
            "links": [
                {"text": collapse(a.get_text(" ")), "href": a.get("href")}
                for a in root.find_all("a", href=True)
                if shown(a)
            ],
        },
        SCHEMA,
        representation,
    )
    profile.openai_page_shape = result["page_shape"]
    evidence = {}
    for item in result["labels"]:
        quote = collapse(item["evidence"])
        if not quote or quote not in collapse(text):
            raise OpenAIError(
                "OpenAI discovery label lacks saved-page evidence"
            )
        evidence[item["label"]] = f"openai:{result['page_shape']}: {quote}"
    profile.labels = [label for label in LABELS if label in evidence]
    if profile.labels:
        profile.markers.pop("empty_or_error_page", None)
    profile.rules_fired = evidence
    profile.page_type = page_type_of(profile.labels)
