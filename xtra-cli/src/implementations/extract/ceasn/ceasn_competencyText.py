"""ceasn:competencyText extraction."""

from implementations.extract_claude import claude_reader
from implementations.extract_openai import openai_reader

PROPERTY = "ceasn:competencyText"

READERS = {
    "ceasn:Competency": {
        "openai": openai_reader(
            'text of the skill item of the list (for example "Critical '
            'Thinking"). The information should be EXACTLY as in the page AND '
            "the FULL PHRASE. DO NOT break phrases. Do not confuse skills "
            "with courses or tools or technologies used. Return the skills "
            "that result after the course is completed. Do not return skills "
            "required for taking the course. Return only the skills that are "
            "gained after taking the course. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
        ),
        "claude": claude_reader(
            'text of the skill item of the list (for example "Critical '
            'Thinking"). The information should be EXACTLY as in the page AND '
            "the FULL PHRASE. DO NOT break phrases. Do not confuse skills "
            "with courses or tools or technologies used. Return the skills "
            "that result after the course is completed. Do not return skills "
            "required for taking the course. Return only the skills that are "
            "gained after taking the course. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
        ),
    },
}
