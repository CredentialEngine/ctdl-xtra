"""Extract explicitly stated course prerequisites."""

from implementations.extract_claude import claude_reader
from implementations.extract_openai import openai_reader

PROPERTY = "ceterms:requires"


def condition_profile(value):
    return [{"ceterms:name": value}]


READERS = {
    "ceterms:Course": {
        "openai": openai_reader(
            "if the text explicitly mentions any course prerequisite(s) or "
            "course requirements, extract them as is - the full text for "
            "prerequisites, as it may contain observations. (If there are "
            "links in the text, only extract the text without links.) Some "
            "courses list their prerequisites as ADVISE (advised courses). In "
            "that case treat them the same as prerequisites and extract the "
            "full text. Exclude separately stated course corequisites, "
            "mutually exclusive courses and courses that must be taken "
            "concurrently; do not omit the prerequisite text simply because "
            "those other conditions are also present. Only extract the text "
            "if it's explicitly stated that the course has "
            "prerequisites/requirements/advised courses. Otherwise return "
            "null. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            convert=None,
        ),
        "claude": claude_reader(
            "if the text explicitly mentions any course prerequisite(s) or "
            "course requirements, extract them as is - the full text for "
            "prerequisites, as it may contain observations. (If there are "
            "links in the text, only extract the text without links.) Some "
            "courses list their prerequisites as ADVISE (advised courses). In "
            "that case treat them the same as prerequisites and extract the "
            "full text. Exclude separately stated course corequisites, "
            "mutually exclusive courses and courses that must be taken "
            "concurrently; do not omit the prerequisite text simply because "
            "those other conditions are also present. Only extract the text "
            "if it's explicitly stated that the course has "
            "prerequisites/requirements/advised courses. Otherwise return "
            "null. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
            convert=None,
        ),
    },
}
