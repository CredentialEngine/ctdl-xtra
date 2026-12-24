"""Claude property extraction helpers. Property definitions and prompts live in
their property modules; this module has no property or class registry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from implementations.claude_llm import object_schema
from implementations.discover_dom import find_main
from implementations.extract_course import course_code
from implementations.extract_run import (
    Extractor,
    Occurrence,
    Reading,
    css_path,
)

COURSE_PROMPT_VERSION = "xtra-claude-course-3"
PROGRAM_PROMPT_VERSION = "xtra-claude-program-1"
ENTITY_PROMPT_VERSION = "xtra-claude-entity-property-1"


def reading_schema(value_type="string"):
    return object_schema(
        {
            "value": {"type": [value_type, "null"]},
            "evidence": {"type": ["string", "null"]},
        }
    )


def complete_page(
    reader, task, data, schema, page, occurrence, *, url_only=False
):
    if url_only:
        return reader.complete(task, data, schema)
    if page.representation.get("markdown") is not None:
        data["saved_markdown"] = page.representation["markdown"]
    elif page.representation.get("image") is not None:
        return reader.complete(
            task, data, schema, image=page.representation["image"]
        )
    else:
        data["content"] = str(occurrence.element)
    return reader.complete(task, data, schema)


def claude_reader(
    instruction,
    *,
    value_type="string",
    url_only=False,
    convert=None,
):
    """Bind Claude property extraction to a shared CTDL class.

    Known occurrences are read one at a time. For classes without a
    shared locator, the model identifies named entities and reads the
    property in the same request.
    """

    def bind(prop, ctdl_class, reader):
        if ctdl_class.occurrences is None:
            if url_only:
                raise ValueError(
                    "URL-only extraction requires a shared entity locator."
                )
            return _bind_named_entities(
                prop, ctdl_class, reader, instruction, value_type, convert
            )
        subject = re.sub(
            r"(?<!^)(?=[A-Z])", " ", ctdl_class.term.split(":", 1)[-1]
        ).lower()

        def read(occurrence, page):
            data = {"url": page.url, "property": prop}
            task = (
                f"Extract only the requested property for the specified {subject}. "
                + instruction
                + " Return null if absent. For a non-null value, "
                "include the original source text in evidence (plain text for inline links). "
                "Never paraphrase, correct spelling or punctuation, or add content."
            )
            if (
                subject == "course"
                and not url_only
                and not occurrence.is_whole_page
                and page.representation
            ):
                data["course_code"] = course_code(occurrence, page)
            result = complete_page(
                reader,
                task,
                data,
                reading_schema(value_type),
                page,
                occurrence,
                url_only=url_only,
            )
            value = result["value"]
            if convert is not None and value is not None:
                value = convert(value)
            return Reading(
                value,
                result["evidence"],
                f"claude:{reader.model}",
                occurrence.css_path,
                "no_candidate" if value is None else "",
            )

        return Extractor(
            prop,
            (ctdl_class,),
            read,
            {
                "strategy": "claude",
                "model": reader.model,
                "prompt_version": {
                    "ceterms:Course": COURSE_PROMPT_VERSION,
                    "ceterms:LearningProgram": PROGRAM_PROMPT_VERSION,
                }.get(ctdl_class.term, "xtra-claude-property-1"),
            },
            True,
        )

    return bind


@dataclass(frozen=True)
class EntityOccurrence(Occurrence):
    value: Any
    evidence: str | None


def _bind_named_entities(
    prop, entity_class, reader, instruction, value_type, convert
):
    """Read properties for model-located entities using the shared identity."""
    schema = object_schema(
        {
            "items": {
                "type": "array",
                "items": object_schema(
                    {
                        "name": {"type": ["string", "null"]},
                        **reading_schema(value_type)["properties"],
                    }
                ),
            }
        }
    )

    def occurrences(page):
        root = find_main(page.soup) or page.soup.body or page.soup
        occurrence = Occurrence(root, css_path(root), True)
        task = (
            entity_class.identification
            + " Extract only the requested property for each entity. "
            + instruction
            + " Return null if the property is absent. "
            "Copy source wording verbatim; do not summarize, correct or invent text. "
            "Return original source text as evidence and the exact printed name as identity. "
            "Return an empty items list if no matching entities are described."
        )
        result = complete_page(
            reader,
            task,
            {"url": page.url, "property": prop},
            schema,
            page,
            occurrence,
        )
        return [
            EntityOccurrence(
                root,
                occurrence.css_path,
                True,
                item["value"],
                item["evidence"],
                term=entity_class.term,
                name=item["name"],
            )
            for item in result["items"]
        ]

    def read(occurrence, page):
        value = occurrence.value
        if convert is not None and value is not None:
            value = convert(value)
        return Reading(
            value,
            occurrence.evidence,
            f"claude:{reader.model}",
            occurrence.css_path,
            "no_candidate" if value is None else "",
        )

    return Extractor(
        prop,
        (entity_class,),
        read,
        {
            "strategy": "claude",
            "model": reader.model,
            "prompt_version": ENTITY_PROMPT_VERSION,
        },
        True,
        occurrence_reader=occurrences,
    )
