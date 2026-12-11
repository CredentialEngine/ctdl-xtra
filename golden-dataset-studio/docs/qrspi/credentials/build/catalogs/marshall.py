"""Marshall (catalog.marshall.edu, Courseleaf): one credential per program page."""
from make_rules import external_id, generated, locator, page_rule, prop, shared


def rules() -> list[dict]:
    return [
        page_rule({"url_regex": ("/programs-az/[^/]+/(?!(?:college-programs|combined-college-professional-degrees)/?$)"
                                 "(?!.*-(?:ma|ms|mse|phd|ba|bs|bfa|edd|dba)/[^/]+)[^/]+"),
                   "forbids_selector": "#programstextcontainer, #coursestextcontainer, "
                                       "h1.page-title:contains('Minor'), h1.page-title:contains('Emphasis'), "
                                       "h1.page-title:contains('emphasis')"},
                  "Pages for one degree or certificate.",
                  "LearningProgram's page rule (a page under /programs-az/<college>/ that is not a department "
                  "landing page), without minors and emphases: no page nested under a degree's page (a URL folder "
                  "ending -ma, -ms, -phd, -bs ...: 133 pages, all emphases) and no 'Minor'/'Emphasis' in the heading.",
                  "Minors and emphases are not credentials in CTDL; they are degreeMinor/degreeConcentration of a "
                  "degree."),
        locator({}, "One credential per page.", "The whole page is the record.",
                "Dual-degree pages ('Pharmacy Dual Degree, PharmD/MBA') stay one record, like LearningProgram."),
        external_id({"rule_type": "regex", "regex": "\\((?:Code:|major code)\\s*([A-Z][A-Z0-9]{3})\\)", "group": 1,
                     "fallback": generated("h1.page-title", page=True)},
                    "The code the page prints ('(Code: S123)'), else credential- and the name.",
                    "LearningProgram's External Identifier rule, with the credential- prefix for generated ones."),
        prop("credential-name", "ceterms:name", "Name",
             {"rule_type": "css", "selector": "h1.page-title", "input": {"from": "page"},
              "transforms": ["collapse_ws"]},
             "The credential's name with its award ('Criminal Justice, M.S.', 'Geospatial Information Science, "
             "Certificate').",
             "The page heading.",
             "Marshall's headings always print the award after the field."),
        prop("credential-description", "ceterms:description", "Description",
             {"rule_type": "css+regex", "join": "\n", "transforms": ["collapse_ws"],
              "selector": "#overviewtextcontainer > p, #overviewtextcontainer > div, #textcontainer > p, "
                          "#textcontainer > div, #semesterplantextcontainer > p",
              "regex": "(?m)^(?!Contact|See |\\S+@)(.{80,})$", "group": 1},
             "The paragraph that introduces the credential.",
             "The first paragraph of 80+ characters in the Overview tab or page text (not a Contact line), else in the Semester Plan tab.",
             "16 of 46 B.A. pages and the B.B.A. pages print no overview; their Semester Plan opens with a sentence about the degree."),
        *shared("marshall"),
    ]
