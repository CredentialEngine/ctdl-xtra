"""The first-pass Assessment Profile rules for Microsoft Learn, in the rule-draft format (`golden-datasets rule
draft`), written to rules/mslearn.json.

    uv run python docs/qrspi/assessment-profiles/tools/make_rules.py

One record per exam card (`[data-learn-uid^="exam."]`): the card holds the exam's code and title, its languages,
its retirement date and what it measures. Exam pages have one card; certification pages have one card per exam the
certification requires. The same exam's card is identical on every page that prints it.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = "learn-microsoft-com-en-us-credentials"
LOC = "locator-assessmentprofile-page"
CARD = '[data-learn-uid^="exam."]'
TITLE = "a.exam-card-title"


def prop(rule_id: str, path: str, label: str, definition: dict, what: str, how: str, why: str = "") -> dict:
    return {"rule_id": rule_id, "kind": "property", "ctdl_property": path, "property_label": label,
            "definition": {"locator": LOC, **definition}, "what": what, "how": how, "why": why, "examples": []}


def rules() -> list[dict]:
    return [
        {"rule_id": "assessmentprofile-page", "kind": "page", "ctdl_property": None, "property_label": None,
         "definition": {"url_regex": "/en-us/credentials/certifications/", "requires_selector": CARD,
                        "label": "AssessmentProfile"},
         "what": "Certification and exam pages that print an exam card.",
         "how": f"A URL under /credentials/certifications/ and at least one exam card (`{CARD}`).",
         "why": "The hub, practice assessments and Applied Skills print no exam card.", "examples": []},
        {"rule_id": LOC, "kind": "locator", "ctdl_property": None, "property_label": None,
         "definition": {"page_rules": ["assessmentprofile-page"], "scope": None, "repeat": CARD,
                        "repeat_filter": None},
         "what": "One assessment per exam card.",
         "how": f"Every `{CARD}` under Schedule exam.",
         "why": "An exam page has one card; a certification page has one per exam it requires (three on the "
                "Office Specialist umbrella certifications).", "examples": []},
        prop("assessmentprofile-external-id", "ceterms:identifier", "External Identifier",
             {"rule_type": "css", "selector": TITLE, "regex": "^Exam\\s+([A-Z0-9]+-[A-Z0-9]+)", "group": 1},
             "The exam code ('AZ-305', '77-726').", "The code in the card's title, 'Exam AZ-305: …'.",
             "One record per exam, keyed by its code (01-questions A6)."),
        prop("assessmentprofile-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": TITLE, "regex": "^Exam\\s+[^:]+:\\s*(.+)$", "group": 1,
              "transforms": ["collapse_ws"]},
             "The exam's title, without 'Exam <code>:'.", "The card's title after the colon.",
             "The code is the External Identifier; the sheet's sample keeps them apart."),
        prop("assessmentprofile-description", "ceterms:description", "Description",
             {"rule_type": "css", "selector": "div.font-size-sm > p", "transforms": ["collapse_ws"]},
             "What the exam measures: the card's paragraph.",
             "The paragraph under Retirement date.",
             "The page's opening paragraphs describe the candidate or the certification, not the exam."),
        prop("assessmentprofile-lifecycle", "ceterms:lifeCycleStatusType", "Life Cycle Status Type",
             {"rule_type": "css", "input": {"from": "page"},
              "selector": 'body:has(a.exam-card-title[href="./"]) .alert.is-warning',
              "classify": [{"pattern": "will (?:be )?retire", "value": "Ceasing", "case": "i"},
                           {"pattern": "\\bretired\\b", "value": "Ceased", "case": "i"}],
              "fallback": {"rule_type": "constant", "value": "Active"}},
             "Active, unless the exam page's Warning says the exam retires (Ceasing) or retired (Ceased).",
             "An exam page's Warning box: 'will retire' → Ceasing, 'retired' → Ceased; no Warning, or a "
             "certification page → Active.",
             "AZ-400's card says 'Retirement date: none' while its Warning says it retires on February 1, 2027. A "
             "certification page's Warning is about the certification: 'Office Specialist: 2016 Master' was retired, "
             "but its three exams' own pages say 'Retirement date: none'."),
        prop("assessmentprofile-language", "ceterms:inLanguage", "Language",
             {"rule_type": "css", "selector": "p:has(> strong:contains('Languages:'))",
              "regex": "Languages:\\s*([\\s\\S]+)", "group": 1,
              "multiple": {"split": "regex", "regex": "(?!Languages:)[A-Z][^,\\n\\t]*[^,\\s]"}},
             "Every language the exam is given in, one value each.",
             "The card's Languages line, split at commas (exam pages) or at each language (certification pages).",
             "The exam's languages, not the page's `lang` (02-research B6)."),
        prop("assessmentprofile-in-catalog", "ceterms:inCatalog", "In Catalog", {"rule_type": "none"},
             "Nothing: Microsoft Learn has no catalog page an exam sits in.", "No rule.",
             "02-research B7."),
        prop("assessmentprofile-subject-webpage", "ceterms:subjectWebpage", "Subject Webpage",
             {"rule_type": "css", "attribute": "data-learn-uid", "regex": "^exam\\.(.+)$", "group": 1,
              "transforms": ["template:https://learn.microsoft.com/en-us/credentials/certifications/exams/{}/"]},
             "The exam's own page, whichever page the card is on.",
             "The card's `data-learn-uid` (`exam.az-305`) as `…/credentials/certifications/exams/az-305/`.",
             "The card's title links there too (`./` on the exam page, `../exams/az-305/` on a certification "
             "page), but a relative link can't be read as one address."),
    ]


def main() -> None:
    (HERE / "rules").mkdir(exist_ok=True)
    doc = {"catalog": CATALOG, "rules": rules()}
    (HERE / "rules" / "mslearn.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print("mslearn", len(doc["rules"]), "rules")


if __name__ == "__main__":
    main()
