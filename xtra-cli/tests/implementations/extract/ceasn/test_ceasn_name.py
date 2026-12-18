from types import SimpleNamespace

from implementations.discover_dom import parse
from implementations.extract.ceasn.ceasn_name import PROPERTY, READERS
from implementations.extract_entities import COMPETENCY_FRAMEWORK
from implementations.extract_run import Page


def test_property_reads_the_model_value_and_original_evidence():
    page = Page(
        "page",
        "https://example.edu/outcomes",
        parse("<main><h1>Learning Outcomes</h1></main>"),
        "",
        {},
    )

    def complete(task, data, schema):
        assert data["property"] == "ceasn:name"
        return {
            "items": [
                {
                    "name": "Learning Outcomes",
                    "value": "Learning Outcomes",
                    "evidence": "Learning Outcomes",
                }
            ]
        }

    reader = SimpleNamespace(model="test-model", complete=complete)
    extractor = READERS[COMPETENCY_FRAMEWORK.term]["openai"](
        PROPERTY, COMPETENCY_FRAMEWORK, reader
    )
    ctdl_class = extractor.classes[0]
    (occurrence,) = extractor.occurrences_for(ctdl_class, page)
    reading = extractor.read(occurrence, page)
    assert reading.value == "Learning Outcomes"
    assert reading.raw_text == "Learning Outcomes"
