"""AVC (avc.elumenapp.com, eLumen): one credential per program page."""
from make_rules import AWARD_IN_NAME, external_id, generated, locator, page_rule, prop, shared


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": "/catalog/[^/]+/program/[^/?#]+$",
                   "requires_selector": "#mainContent #accordion-program-builder-rules"},
                  "Pages at /catalog/2026-27/program/<name>, one degree or certificate each.",
                  "LearningProgram's page rule: /program/ in the address and the 'Program Requirements' section.",
                  "Course pages are left out even when their title says Certification or License ('Radio Telephone "
                  "License' prepares for the FCC's license; 'Tutor Certification' is certified by a tutoring "
                  "association): AVC doesn't issue those. AVC prints no minors or emphases as program pages."),
        locator({}, "One credential per page.", "The whole page is the record."),
        external_id(generated("header.header h2"),
                    "credential- and the normalized name ('credential-administration-of-justice-aa').",
                    "AVC prints no program code, so every credential gets a generated id from its heading."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": "header.header h2", "transforms": ["collapse_ws"]},
             "The name with its award as the orange header prints it ('Administration of Justice AA').",
             "The header's `h2` (LearningProgram's Name rule)."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css", "selector": "div.introtext", "transforms": ["collapse_ws"]},
             "The introduction above Program Requirements, whole.",
             "LearningProgram's Description rule: `div.introtext`."),
        *shared("avc"),
    ]
