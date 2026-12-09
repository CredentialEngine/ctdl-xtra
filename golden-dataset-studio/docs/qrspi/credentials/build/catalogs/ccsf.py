"""CCSF (ccsf.curricunet.com, CurricUNET): one credential per program page."""
from make_rules import external_id, generated, locator, page_rule, prop, shared

NAME = '.content-block[data-presentationtype="richtext"]'


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": "/catalog/iq/programs/[^/]+/\\d+/\\d+$"},
                  "Pages for one degree or certificate, at /catalog/iq/programs/<area>/<id>/<id>.",
                  "The program address alone: LearningProgram's page rule without its two filters.",
                  "LearningProgram leaves out the four 'Liberal Arts and Sciences: Emphasis in ...' pages (each is "
                  "an AA or AS degree) and needs a 'Program Summary' heading, which 'Motorcycle Technician – AS "
                  "Degree' lacks. CCSF prints no minors; every program address is one award."),
        locator({}, "One credential per page.", "The whole page is the record."),
        external_id(generated(NAME),
                    "credential- and the normalized name ('credential-acting-certificate-of-achievement').",
                    "CCSF prints no program code, so every credential gets a generated id from its heading."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": NAME, "transforms": ["collapse_ws"]},
             "The name with its award as the page prints it ('Acting – Certificate of Achievement').",
             "The program title block (LearningProgram's Name rule)."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css+regex", "selector": ".curriculum-presentation-item-wrapper:has(> h4)",
              "regex": "Program Summary\\s*([\\s\\S]*?)\\s*Learning Outcomes:", "group": 1,
              "transforms": ["strip", "collapse_ws"]},
             "The Program Summary text, up to the learning outcomes.",
             "LearningProgram's Description rule."),
        *shared("ccsf"),
    ]
