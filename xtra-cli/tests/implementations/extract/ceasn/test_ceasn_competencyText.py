from types import SimpleNamespace

from implementations.discover_dom import parse
from implementations.extract.ceasn.ceasn_competencyText import PROPERTY, READERS
from implementations.extract_entities import COMPETENCY
from implementations.extract_run import Page


def test_property_reads_the_model_value_and_original_evidence():
    page = Page(
        "page",
        "https://example.edu/outcomes",
        parse("<main><h1>Write clearly.</h1></main>"),
        "",
        {},
    )

    def complete(task, data, schema):
        assert data["property"] == "ceasn:competencyText"
        return {
            "items": [
                {
                    "name": "Write clearly.",
                    "value": "Write clearly.",
                    "evidence": "Write clearly.",
                }
            ]
        }

    reader = SimpleNamespace(model="test-model", complete=complete)
    extractor = READERS[COMPETENCY.term]["openai"](PROPERTY, COMPETENCY, reader)
    ctdl_class = extractor.classes[0]
    (occurrence,) = extractor.occurrences_for(ctdl_class, page)
    reading = extractor.read(occurrence, page)
    assert reading.value == "Write clearly."
    assert reading.raw_text == "Write clearly."
