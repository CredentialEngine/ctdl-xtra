"""WVU (catalog.wvu.edu, Courseleaf): one credential per program page."""
from make_rules import AWARD_IN_NAME, external_id, generated, locator, page_rule, prop, shared


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": "^(?!.*/minors/)(?!.*/(?:potomacstatecollegeofwvu/liberalarts|undergraduate/"
                                "cocurricularprograms|undergraduate/eberlycollegeofartsandsciences|undergraduate/"
                                "schoolofdentistry|westvirginiauniversityinstituteoftechnology/schoolofbusiness)/$)",
                   "requires_selector": "table.sc_courselist",
                   "forbids_selector": "h1.page-title:contains('Minor')"},
                  "Pages for one degree or certificate, with its course list.",
                  "LearningProgram's page rule (a `table.sc_courselist`, minus five landing pages), without minors: "
                  "no `/minors/` in the URL and no 'Minor' in the heading.",
                  "A minor is not a credential in CTDL; it is the degreeMinor property of a degree."),
        locator({}, "One credential per page.", "The whole page is the record.",
                "A few pages name two awards ('Coaching and Teaching Studies, Ph.D., Ed.D.'); they stay one record "
                "for now, like LearningProgram."),
        external_id({"rule_type": "css+regex", "selector": "#textcontainer, .tab_content", "join": "\n",
                     "regex": "(?:Major|Certificate) Code\\s*[:\\-–]?\\s*(?!(?:1160|3075|3076|3712|8948)\\b)"
                              "([A-Z]{0,3}\\d{2,4})\\b", "group": 1,
                     "fallback": generated("h1", page=True)},
                    "The code the page prints (Major Code 2166, Certificate Code CG17), else credential- and the name.",
                    "LearningProgram's External Identifier rule, with the credential- prefix for generated ones."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css+regex", "selector": "h1", "input": {"from": "page"}, "transforms": ["collapse_ws"],
              "regex": AWARD_IN_NAME,
              "fallback": {"rule_type": "css", "selector": ", ".join(
                  f"#textcontainer h2:contains('{w}')" for w in ("Certificate", "Ph.D", "M.B.A", "M.S.W", "Master of",
                                                                  "Bachelor of", "Doctor", "Degree", "A.A.S", "B.S.", "B.A.")),
                           "transforms": ["collapse_ws"]}},
             "The credential's name with its award ('Accountancy, M.Acc.', 'Graduate Certificate in University "
             "Teaching').",
             "The page heading when it names an award; else the first heading in the content that says "
             "Certificate.",
             "47 of 50 WVU certificate pages print only the field in the page heading ('University Teaching') and "
             "the award in the next heading (layout-variation research)."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css", "selector": "#textcontainer h2:contains('Nature of the Program') + p",
              "transforms": ["collapse_ws"],
              "fallback": {"rule_type": "css", "selector": "#textcontainer > p:not(:contains('Department website'))"
                                                           ":not(:contains('Please use this link')):not(:contains('NOTE:'))",
                           "transforms": ["collapse_ws"]}},
             "The paragraph that introduces the credential.",
             "LearningProgram's Description rule: the paragraph under 'Nature of the Program', else the Overview's "
             "first paragraph."),
        *shared("wvu"),
    ]
