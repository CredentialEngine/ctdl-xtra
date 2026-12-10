"""UALR (catalog.ualr.edu, Acalog): one credential per program page (preview_program.php)."""
from make_rules import AWARD_IN_NAME, external_id, generated, locator, page_rule, prop, shared

TITLE = "#acalog-page-title"


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": "/preview_program\\.php\\?(?!.*\\bpoid=11030\\b)",
                   "requires_selector": TITLE,
                   "forbids_selector": f"{TITLE}:contains('Minor'):not(:contains('Licensure')), "
                                      f"{TITLE}:contains('Endorsement')"},
                  "Program pages for one degree or certificate.",
                  "LearningProgram's page rule (preview_program.php with a page title, minus poid=11030, the General "
                  "Core Requirements), without minors and endorsements: no 'Minor' or 'Endorsement' in the title.",
                  "A minor is not a credential in CTDL; it is the degreeMinor property of a degree. An endorsement "
                  "adds to a teaching license. 'Education Minor and Teacher Licensure' stays: it leads to a license. "
                  "Three pages that are not awards remain (the Law School's Full-Time / Part-Time Curriculum plans "
                  "for the J.D., Pre-professional Studies); excluding them by title word would also drop 'Curriculum "
                  "and Instruction, M.Ed.'."),
        locator({}, "One credential per page.", "The whole page is the record.",
                "Department pages (preview_entity.php) also name degrees, but each has its own program page."),
        external_id(generated(TITLE),
                    "credential- and the normalized name ('credential-accounting-b-s').",
                    "UALR program pages print no program code, so the id is generated from the page title, as "
                    "LearningProgram's External Identifier rule does (with the credential- prefix)."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": TITLE, "transforms": ["collapse_ws"]},
             "The credential's name with its award ('Accounting, B.B.A.', 'Certificate of Proficiency in ...').",
             "The page title, as in LearningProgram's Name rule."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css", "selector": ".program_description", "transforms": ["collapse_ws"],
              "fallback": {"rule_type": "css",
                           "selector": ".custom_leftpad_20 > div.acalog-core:first-child"
                                       " > h2:first-child:not(:contains('Admission')) + hr + p",
                           "transforms": ["collapse_ws"]}},
             "The paragraph that introduces the credential.",
             "The program description block, else the paragraph under the page's first heading unless that heading "
             "is Admission Requirements.",
             "LearningProgram's Description rule reads `div.acalog-core:first-child:not(:has(> h2:contains("
             "'Admission'))) > p`, but Acalog's unclosed sections parse as one nested div, so on 20 pages that "
             "div holds the Admission heading too and the rule found nothing (or, without the :has, every "
             "paragraph on the page). Taking the one paragraph after the first heading avoids both."),
        *shared("ualr"),
    ]
