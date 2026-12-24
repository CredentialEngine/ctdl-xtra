"""ceasn:name extraction."""

from implementations.extract_claude import claude_reader
from implementations.extract_openai import openai_reader

PROPERTY = "ceasn:name"

READERS = {
    "ceasn:CompetencyFramework": {
        "openai": openai_reader(
            "The name of the encompassing or overarching skill or competency "
            "or learning program or course that will lead to obtaining the "
            "skill or competency or learning outcome. Usually this value is "
            "the same for the entire list but should be set according to the "
            "hierarchy structure of the page. Copy the complete printed "
            "framework name or heading verbatim, without changing its casing, "
            "trimming phrases or removing text that forms part of that name. "
            "Copy the requested value verbatim from the supplied source. "
            "Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "The name of the encompassing or overarching skill or competency "
            "or learning program or course that will lead to obtaining the "
            "skill or competency or learning outcome. Usually this value is "
            "the same for the entire list but should be set according to the "
            "hierarchy structure of the page. Copy the complete printed "
            "framework name or heading verbatim, without changing its casing, "
            "trimming phrases or removing text that forms part of that name. "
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
