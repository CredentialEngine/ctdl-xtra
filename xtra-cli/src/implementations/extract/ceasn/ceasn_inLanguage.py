"""ceasn:inLanguage extraction."""

from implementations.extract_claude import claude_reader
from implementations.extract_openai import openai_reader

PROPERTY = "ceasn:inLanguage"

READERS = {
    "ceasn:Competency": {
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
