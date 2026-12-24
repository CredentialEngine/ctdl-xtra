from __future__ import annotations

from implementations.discover_dom import parse
from implementations.extract_course import COURSE
from implementations.extract_entities import COMPETENCY, LEARNING_PROGRAM
from implementations.extract_openai import openai_reader
from implementations.extract_run import Page
from xtra.catalog.extract import extractors


def openai_extractor(prop, reader, ctdl_class="ceterms:Course"):
    return extractors(strategy="openai", ctdl_class=ctdl_class, context=reader)[
        prop
    ]


class Reader:
    model = "test-model"

    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = 0

    def complete(self, task, data, schema):
        self.calls += 1
        return next(self.responses)


def page(html):
    return Page("page", "https://example.edu/course", parse(html), "", {})


def test_reuses_course_occurrence_and_identity_without_evidence_validation():
    saved = page("<main><h1>ENG 101 - Writing</h1><p>Write clearly.</p></main>")
    occurrence = COURSE.occurrences(saved)[0]
    original = extractors()["ceterms:name"]
    reader = Reader(
        [
            {"value": "Invented", "evidence": "Invented"},
            {"value": "Writing", "evidence": "ENG 101 - Writing"},
        ]
    )
    extractor = openai_extractor(original.prop, reader)
    assert extractor.classes == original.classes
    assert (
        extractor.classes[0].resource_id(occurrence, saved, "catalog")
        == "catalog_ENG101"
    )
    reading = extractor.read(occurrence, saved)
    assert reading.value == "Invented"
    assert reading.raw_text == "Invented"
    assert reading.strategy == "openai:test-model"
    assert reader.calls == 1
    assert original.strategy_metadata == {"strategy": "naive"}


def test_prerequisites_are_verbatim():
    saved = page(
        "<main><h1>ENG 101 - Writing</h1><p>Prerequisite: ENG 100.</p></main>"
    )
    occurrence = COURSE.occurrences(saved)[0]
    extractor = openai_extractor(
        "ceterms:requires",
        Reader([{"value": "ENG 100.", "evidence": "Prerequisite: ENG 100."}]),
    )
    reading = extractor.read(occurrence, saved)
    assert reading.value == "ENG 100."
    assert reading.raw_text == "Prerequisite: ENG 100."


def test_competency_multiple_occurrences_have_stable_ids():
    saved = page(
        "<main><h1>Learning outcomes</h1><ul><li>Write clearly.</li><li>Read closely.</li></ul></main>"
    )
    items = [
        {"name": name, "value": name, "evidence": name}
        for name in ("Write clearly.", "Read closely.")
    ]
    extractor = openai_extractor(
        "ceasn:competencyText",
        Reader([{"items": items}, {"items": items[::-1]}]),
        "ceasn:Competency",
    )
    ctdl_class = extractor.classes[0]
    assert ctdl_class is COMPETENCY
    first = extractor.occurrences_for(ctdl_class, saved)
    second = extractor.occurrences_for(ctdl_class, saved)
    assert [extractor.read(o, saved).value for o in first] == [
        "Write clearly.",
        "Read closely.",
    ]
    assert [ctdl_class.resource_id(o, saved, "catalog") for o in first] == [
        ctdl_class.resource_id(o, saved, "catalog") for o in second[::-1]
    ]


def test_markdown_description_with_inline_links_is_written_verbatim():
    from dataclasses import replace

    description = "Was SOWK 8504.. Integrating knowledge from SCWK 80233 and SCWK 89043. Graded credit/no credit."
    saved = page(
        "<main><h1>SCWK 80455 - Internship II</h1><p>Was SOWK 8504.. Integrating knowledge from <a href='a'>SCWK 80233</a> and <a href='b'>SCWK 89043</a>. Graded credit/no credit.</p></main>"
    )
    markdown = "# SCWK 80455 - Internship II\n\nWas SOWK 8504.. Integrating knowledge from [SCWK 80233](a) and [SCWK 89043](b). Graded credit/no credit."
    saved = replace(saved, representation={"markdown": markdown})

    class MarkdownReader(Reader):
        def complete(self, task, data, schema):
            assert data == {
                "url": saved.url,
                "property": "ceterms:description",
                "saved_markdown": markdown,
            }
            return super().complete(task, data, schema)

    reader = MarkdownReader([{"value": description, "evidence": description}])
    extractor = openai_extractor("ceterms:description", reader)
    reading = extractor.read(COURSE.occurrences(saved)[0], saved)
    assert reading.value == reading.raw_text == description
    assert not reading.reason
    assert reader.calls == 1


def test_model_null_and_unmodified_text_are_written_without_retry():
    saved = page("<main><h1>ENG 101 - Writing</h1></main>")
    occurrence = COURSE.occurrences(saved)[0]
    original = extractors()["ceterms:description"]
    reader = Reader(
        [
            {"value": None, "evidence": None},
            {
                "value": "  An incorrect value.  ",
                "evidence": "  Unmatched evidence.  ",
            },
        ]
    )
    extractor = openai_extractor(original.prop, reader)
    first = extractor.read(occurrence, saved)
    assert (
        first.value is None
        and first.reason == "no_candidate"
        and reader.calls == 1
    )
    second = extractor.read(occurrence, saved)
    assert second.value == "  An incorrect value.  "
    assert second.raw_text == "  Unmatched evidence.  "
    assert not second.reason and reader.calls == 2


def test_url_derived_identifier_does_not_bypass_openai_or_change_resource_identity():
    from dataclasses import replace

    saved = replace(
        page("<main><h1>Python Programming for Data Science 2</h1></main>"),
        url="https://training.example.edu/portal/training?cmd=catalog&course=109497",
    )
    occurrence = COURSE.occurrences(saved)[0]
    reader = Reader(
        [{"value": "Model identifier", "evidence": "Model evidence"}]
    )
    extractor = openai_extractor("ceterms:identifier", reader)
    assert extractor.read(occurrence, saved).value == "Model identifier"
    assert reader.calls == 1
    assert COURSE.resource_id(occurrence, saved, "c") == "c_109497"


def test_description_prompt_keeps_historical_course_references():
    from dataclasses import replace

    description = "Was CSPS 7326. Explores community philanthropy."
    markdown = (
        "# CSPS 72643 - (was 7326) Philanthropy\n\nThree credit hours.\n\n"
        + description
    )
    saved = replace(
        page(
            "<main><h1>CSPS 72643 - (was 7326) Philanthropy</h1><p>"
            + description
            + "</p></main>"
        ),
        representation={"markdown": markdown},
    )

    class DescriptionReader(Reader):
        def complete(self, task, data, schema):
            assert "every sentence and paragraph" in task
            assert "former course codes or titles" in task
            assert "even if repeated in the title" in task
            assert "Do not summarize, deduplicate, omit" in task
            assert data["saved_markdown"] == markdown
            return super().complete(task, data, schema)

    reader = DescriptionReader(
        [{"value": description, "evidence": description}]
    )
    extractor = openai_extractor("ceterms:description", reader)
    reading = extractor.read(COURSE.occurrences(saved)[0], saved)
    assert reading.value == reading.raw_text == description
    assert (
        extractor.strategy_metadata["prompt_version"] == "xtra-openai-course-3"
    )
    assert reader.calls == 1


def test_in_catalog_sends_only_source_url_and_writes_model_response():
    from dataclasses import replace

    url = "https://example.edu/course?catoid=42&coid=131552"
    original = page(
        "<main><h1>CSPS 72643 - Philanthropy</h1><p>2026-2027 Graduate Catalog</p></main>"
    )

    class URLReader(Reader):
        def complete(self, task, data, schema):
            assert data == {"url": url, "property": "ceterms:inCatalog"}
            assert "top-level url field" in task
            assert "query parameters and their order" in task
            assert "both value and evidence" in task
            return super().complete(task, data, schema)

    for representation in (
        {},
        {"markdown": "2026-2027 Graduate Catalog"},
        {"image": b"unused"},
    ):
        saved = replace(original, url=url, representation=representation)
        reader = URLReader(
            [
                {"value": url, "evidence": url},
                {"value": "incorrect", "evidence": "incorrect"},
            ]
        )
        extractor = openai_extractor("ceterms:inCatalog", reader)
        occurrence = COURSE.occurrences(saved)[0]
        reading = extractor.read(occurrence, saved)
        assert reading.value == reading.raw_text == url
        assert reader.calls == 1
        # Baseline scoring, not extraction code, detects incorrect responses.
        reading = extractor.read(occurrence, saved)
        assert reading.value == reading.raw_text == "incorrect"
        assert reader.calls == 2


def test_program_naive_and_openai_share_occurrence_and_resource_id():
    from extract_doubles import program_page

    term = "ceterms:LearningProgram"
    saved = program_page("acalog-program-overview")
    naive = extractors(ctdl_class=term)["ceterms:name"]
    reader = Reader([{"value": "Model answer", "evidence": "Model evidence"}])
    ai = openai_extractor("ceterms:name", reader, term)
    assert naive.classes[0] is ai.classes[0]
    cls = naive.classes[0]
    (occurrence,) = cls.occurrences(saved)
    identity = cls.resource_id(occurrence, saved, "catalog")
    assert identity.startswith("catalog_program-")
    assert ai.read(occurrence, saved).value == "Model answer"
    assert reader.calls == 1
    # Property extraction must call OpenAI, even for a derived identifier.
    reader = Reader(
        [{"value": "Model identifier", "evidence": "Model evidence"}]
    )
    identifier = openai_extractor("ceterms:identifier", reader, term)
    reading = identifier.read(occurrence, saved)
    assert reading.value == "Model identifier"
    assert reading.raw_text == "Model evidence"
    assert reading.strategy == "openai:test-model"
    assert reader.calls == 1
    # Shared record identity is independent of the extracted property value.
    assert cls.resource_id(occurrence, saved, "catalog") == identity


def test_program_credit_openai_uses_string_schema_and_program_prompt():
    from extract_doubles import program_page

    class ProgramReader(Reader):
        def complete(self, task, data, schema):
            assert "specified learning program" in task
            assert schema["properties"]["value"]["type"] == ["string", "null"]
            return super().complete(task, data, schema)

    saved = program_page("acalog-program-overview")
    reader = ProgramReader([{"value": "120", "evidence": "120 credit hours"}])
    extractor = openai_extractor(
        "ceterms:creditValue.schema:value", reader, "ceterms:LearningProgram"
    )
    (occurrence,) = extractor.classes[0].occurrences(saved)
    assert extractor.read(occurrence, saved).value == "120"


def test_program_language_is_verbatim_and_not_inferred():
    from dataclasses import replace

    class ProgramReader(Reader):
        def complete(self, task, data, schema):
            assert "specified learning program" in task
            assert "languages of individual courses" in task
            assert schema["properties"]["value"]["type"] == ["string", "null"]
            assert data["property"] == "ceterms:inLanguage"
            assert "ASL" in data["content"] and "French" in data["content"]
            return super().complete(task, data, schema)

    saved = replace(
        page(
            "<html lang='en'><body><main><h1>Interpreting</h1>"
            "<p>This program is taught in ASL.</p>"
            "<p>One course is taught in French.</p></main></body></html>"
        ),
        url="https://example.edu/program",
    )
    reader = ProgramReader(
        [
            {"value": "ASL", "evidence": "This program is taught in ASL."},
            {"value": None, "evidence": None},
        ]
    )
    extractor = openai_extractor(
        "ceterms:inLanguage", reader, "ceterms:LearningProgram"
    )
    assert extractor.classes[0] is LEARNING_PROGRAM
    (occurrence,) = extractor.classes[0].occurrences(saved)
    reading = extractor.read(occurrence, saved)
    assert reading.value == "ASL"
    assert reading.raw_text == "This program is taught in ASL."
    assert reading.strategy == "openai:test-model"
    assert extractor.read(occurrence, saved).value is None
    assert reader.calls == 2


def test_program_identifier_never_falls_back_to_naive(monkeypatch):
    from extract_doubles import program_page

    from implementations.extract.ceterms import ceterms_identifier

    def naive_must_not_run(*args, **kwargs):
        raise AssertionError("An OpenAI property called a naive reader")

    monkeypatch.setattr(
        ceterms_identifier, "read_learning_program", naive_must_not_run
    )
    saved = program_page("acalog-program-overview")
    reader = Reader(
        [
            {"value": None, "evidence": None},
            {"value": "model-value", "evidence": "model-evidence"},
        ]
    )
    extractor = openai_extractor(
        "ceterms:identifier", reader, "ceterms:LearningProgram"
    )
    (occurrence,) = extractor.classes[0].occurrences(saved)
    assert extractor.read(occurrence, saved).value is None
    reading = extractor.read(occurrence, saved)
    assert reading.value == "model-value"
    assert reading.raw_text == "model-evidence"
    assert reader.calls == 2


def test_same_factory_binds_shared_classes_for_both_occurrence_modes():
    from extract_doubles import program_page

    bind = openai_reader("Copy the printed value.")
    saved_course = page("<main><h1>ENG 101 - Writing</h1></main>")
    saved_program = program_page("acalog-program-overview")
    for cls, saved in (
        (COURSE, saved_course),
        (LEARNING_PROGRAM, saved_program),
    ):
        reader = Reader([{"value": "Model value", "evidence": "Evidence"}])
        extractor = bind("ceterms:name", cls, reader)
        assert extractor.classes[0] is cls
        (occurrence,) = extractor.occurrences_for(cls, saved)
        assert extractor.read(occurrence, saved).value == "Model value"
        assert reader.calls == 1

    reader = Reader(
        [
            {
                "items": [
                    {"name": "Write clearly", "value": "en", "evidence": "en"}
                ]
            }
        ]
    )
    extractor = bind("ceasn:inLanguage", COMPETENCY, reader)
    assert extractor.classes[0] is COMPETENCY
    (occurrence,) = extractor.occurrences_for(COMPETENCY, saved_course)
    assert extractor.read(occurrence, saved_course).value == "en"
    assert reader.calls == 1
